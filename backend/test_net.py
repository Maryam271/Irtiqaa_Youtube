import urllib.request
import urllib.error
import socket

def test():
    url = "https://d35qg8ac0yw4p7.cloudfront.net/cli/1.4.1/adal-1.4.1-win32-x64.zip"
    print("Testing urllib connection to cloudfront...")
    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'},
            method='HEAD'
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            print(f"Success! Status code: {response.status}")
    except urllib.error.URLError as e:
        print(f"URLError: {e}")
    except socket.timeout as e:
        print(f"Socket timeout: {e}")
    except Exception as e:
        print(f"Other exception: {e}")

if __name__ == "__main__":
    test()
