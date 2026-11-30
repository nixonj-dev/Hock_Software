import dropbox

# 1. Paste your App Key and App Secret here
APP_KEY = 'r0lcbmui2gmlmq9'
APP_SECRET = '5stl1n1s2g1llpu'

def get_refresh_token():
    # Start the OAuth flow requiring 'offline' access (this gives us the refresh token)
    auth_flow = dropbox.DropboxOAuth2FlowNoRedirect(
        APP_KEY, 
        APP_SECRET, 
        token_access_type='offline'
    )
    
    authorize_url = auth_flow.start()
    
    print("--- DROPBOX AUTHORIZATION ---")
    print("1. Click this link (or copy/paste it into your browser):")
    print(f"\n{authorize_url}\n")
    print("2. Click 'Allow' (log into Dropbox if prompted).")
    print("3. Dropbox will give you a short Authorization Code.")
    
    auth_code = input("\nPaste the Authorization Code here and press Enter: ").strip()
    
    try:
        oauth_result = auth_flow.finish(auth_code)
        print("\n✅ SUCCESS! Here is your permanent Refresh Token:")
        print("-" * 50)
        print(oauth_result.refresh_token)
        print("-" * 50)
        print("You can now safely delete this script.")
    except Exception as e:
        print(f"\n❌ Error getting token: {e}")

if __name__ == "__main__":
    get_refresh_token()