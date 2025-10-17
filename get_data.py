import os
import requests
from flask import Flask, request
from urllib.parse import urlencode
from dotenv import load_dotenv
import webbrowser
import threading
import time

# Load secrets from .env
load_dotenv()
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI")
SCOPES = "openid profile email w_member_social "

app = Flask(__name__)
ACCESS_TOKEN = None
USER_URN = None
oauth_complete = False
server_ready = False

# Step 1: generate OAuth URL and open in browser
def start_oauth():

    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES
    }
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urlencode(params)
    print("Opening browser for OAuth login...")
    time.sleep(1)  # Extra safety delay
    webbrowser.open(url)

# Add a health check route to verify server is running
@app.route("/")
def index():
    return "Server is running. Waiting for OAuth callback..."

# Step 2: OAuth redirect handler
@app.route("/callback")
def callback():
    global ACCESS_TOKEN, oauth_complete, USER_URN
    code = request.args.get("code")
    error = request.args.get("error")
    
    if error:
        oauth_complete = True
        return f"OAuth error: {error}"
    
    if not code:
        oauth_complete = True
        return "No code received"

    print("\nReceived OAuth callback!")
    
    # Step 3: exchange code for access token
    token_url = "https://www.linkedin.com/oauth/v2/accessToken"
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET
    }
    
    try:
        response = requests.post(token_url, data=data)
        response.raise_for_status()
        ACCESS_TOKEN = response.json().get("access_token")
        print("Access token obtained!")
        
        # Get user profile to extract URN
        get_user_profile()
        
        oauth_complete = True
        
        return "<h1>Success!</h1><p>Access token obtained! Fetching your posts...</p><p>You can close this window and return to your terminal.</p>"
    except Exception as e:
        print(f"Error: {e}")
        oauth_complete = True
        return f"Error getting access token: {str(e)}"

def get_user_profile():
    """Fetch user profile to get the person URN"""
    global USER_URN
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    
    try:
        # Use userinfo endpoint with OpenID
        r = requests.get("https://api.linkedin.com/v2/userinfo", headers=headers)
        r.raise_for_status()
        profile = r.json()
        
        # Extract sub which contains the user ID
        user_id = profile.get("sub")
        if user_id:
            USER_URN = f"urn:li:person:{user_id}"
            print(f"Your URN: {USER_URN}")
        else:
            print("Could not extract user URN from profile")
            print(f"Profile response: {profile}")
    except Exception as e:
        print(f"Error fetching profile: {e}")

# Step 4: fetch your posts and impressions
def fetch_posts():
    if not ACCESS_TOKEN:
        print("No access token available")
        return
    
    if not USER_URN:
        USER_URN_input = input("\nEnter your LinkedIn URN (e.g., urn:li:person:XXXXXXXX) or press Enter to skip: ").strip()
        if USER_URN_input:
            globals()['USER_URN'] = USER_URN_input
        else:
            print("No URN provided, cannot fetch posts")
            return

    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    
    # Note: LinkedIn's Share API requires specific permissions
    posts_url = f"https://api.linkedin.com/v2/ugcPosts?q=authors&authors=List({USER_URN})"
    
    try:
        print(f"\nFetching posts from: {posts_url}")
        r = requests.get(posts_url, headers=headers)
        
        print(f"Status code: {r.status_code}")
        
        if r.status_code != 200:
            print(f"Error response: {r.text}")
            return
            
        r.raise_for_status()
        posts = r.json().get("elements", [])
        
        if not posts:
            print("\nNo posts found. This could be due to:")
            print("- No posts authored by this account")
            print("- Missing required permissions (need w_member_social)")
            print("- Incorrect URN format")
            return

        print(f"\nFound {len(posts)} posts:")
        
        for i, post in enumerate(posts, 1):
            # Extract post text
            share_content = post.get("specificContent", {}).get("com.linkedin.ugc.ShareContent", {})
            text = share_content.get("shareCommentary", {}).get("text", "No text")
            urn = post.get("id")
            
            print(f"\n--- Post {i} ---")
            print(f"Text: {text[:150]}...")  # Show first 150 chars
            print(f"URN: {urn}")
            
            # Fetch impressions - note this requires specific org permissions
            try:
                encoded_urn = requests.utils.quote(urn, safe='')
                analytics_url = f"https://api.linkedin.com/v2/organizationalEntityShareStatistics?q=organizationalEntity&organizationalEntity={encoded_urn}"
                
                r2 = requests.get(analytics_url, headers=headers)
                
                if r2.status_code == 200:
                    analytics = r2.json()
                    impressions = analytics.get("totalShareStatistics", {}).get("impressionCount", "N/A")
                    print(f"Impressions: {impressions}")
                else:
                    print(f"Analytics unavailable (status {r2.status_code})")
                    if r2.status_code == 403:
                        print("Note: Personal post analytics require Marketing Developer Platform access")
            except Exception as e:
                print(f"Could not fetch analytics: {e}")
                
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        if hasattr(e, 'response'):
            print(f"Response: {e.response.text}")
    except Exception as e:
        print(f"Error fetching posts: {e}")

def run_flask():
    global server_ready
    # Signal that server is ready after a short delay
    def mark_ready():
        time.sleep(2)
        server_ready = True
    threading.Thread(target=mark_ready, daemon=True).start()
    
    app.run(port=8000, debug=False, use_reloader=False)

if __name__ == "__main__":
    print("=" * 60)
    print("LinkedIn OAuth Flow")
    print("=" * 60)
    print(f"\nREDIRECT_URI in .env: {REDIRECT_URI}")
    print("Make sure this matches EXACTLY in your LinkedIn app settings!")
    print("\nStarting Flask server on http://localhost:8000")
    print("=" * 60)
    
    # Run Flask in a separate thread
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    
    # Start OAuth flow in another thread (waits for server)
    oauth_thread = threading.Thread(target=start_oauth, daemon=True)
    oauth_thread.start()
    
    # Wait for OAuth to complete
    print("\nWaiting for OAuth callback...")
    timeout = 180  # 3 minutes
    start_time = time.time()
    
    while not oauth_complete and (time.time() - start_time) < timeout:
        time.sleep(1)
    
    if oauth_complete and ACCESS_TOKEN:
        print("\n" + "=" * 60)
        print("OAuth successful!")
        print("=" * 60)
        time.sleep(2)  # Give time for any pending operations
        fetch_posts()
    else:
        print("\n" + "=" * 60)
        print("OAuth failed or timeout")
        print("=" * 60)
        print("\nTroubleshooting:")
        print("1. Check that REDIRECT_URI in .env matches your LinkedIn app exactly")
        print("2. Verify your app has the correct scopes enabled")
        print("3. Make sure http://localhost:8000/callback is in Authorized Redirect URLs")
