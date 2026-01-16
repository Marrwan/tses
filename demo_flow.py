import requests
import redis
import time
import sys

# Configuration
BASE_URL = "http://localhost:8000/api/v1"
EMAIL = "demo_user@example.com"
REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 0

def run_demo():
    print(f"🚀 Starting Automated Demo Flow for {EMAIL}...\n")

    # 1. Request OTP
    print(f"1️⃣  Requesting OTP for {EMAIL}...")
    try:
        response = requests.post(f"{BASE_URL}/auth/otp/request", json={"email": EMAIL})
        if response.status_code == 202:
            print("   ✅ Success! OTP has been generated and 'sent'.")
        else:
            print(f"   ❌ Failed: {response.text}")
            return
    except Exception as e:
        print(f"   ❌ Connection Error: {e}")
        print("      (Make sure the server is running on localhost:8000)")
        return

    # 2. Retrieve OTP from Redis (Simulating checking email)
    print(f"\n2️⃣  Retrieving OTP from Redis (simulating email check)...")
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)
        otp_key = f"otp:{EMAIL}"
        otp = r.get(otp_key)
        
        if otp:
             print(f"   ✅ Found OTP in Redis: [{otp}]")
        else:
             print("   ❌ OTP not found in Redis! (Is Redis running? Has 5min TTL expired?)")
             return
    except Exception as e:
        print(f"   ❌ Redis Error: {e}")
        print("      (Make sure Redis is running on localhost:6379)")
        return

    # 3. Verify OTP
    print(f"\n3️⃣  Verifying OTP [{otp}]...")
    try:
        response = requests.post(f"{BASE_URL}/auth/otp/verify", json={"email": EMAIL, "otp": otp})
        if response.status_code == 200:
            print("   ✅ Verification Successful!")
            tokens = response.json()
            access_token = tokens.get('access')
            print(f"   🔑 Received Access Token: {access_token[:20]}...")
        else:
            print(f"   ❌ Verification Failed: {response.text}")
            return
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    # 4. Access Audit Logs (Authenticated)
    print(f"\n4️⃣  Fetching Audit Logs (Protected Endpoint)...")
    try:
        headers = {"Authorization": f"Bearer {access_token}"}
        response = requests.get(f"{BASE_URL}/audit/logs", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            count = data.get('count', 0)
            results = data.get('results', [])
            print(f"   ✅ Success! Found {count} audit logs.")
            print("   📄 Recent Logs:")
            for log in results[:3]:
                print(f"      - [{log['created_at']}] {log['event']} ({log['email']})")
        else:
            print(f"   ❌ Failed to fetch logs: {response.status_code} {response.text}")
    except Exception as e:
        print(f"   ❌ Error: {e}")

    print("\n🎉 Demo Complete!")

if __name__ == "__main__":
    run_demo()
