"""
Test script for admin panel backend API
"""
import requests
import json

BASE_URL = "http://localhost:8000/secure-admin-panel/api"

def print_section(title):
    print(f"\n{'-'*60}")
    print(f"  {title}")
    print(f"{'-'*60}\n")

# Test 1: Admin Login
print_section("TEST 1: Admin Login")

try:
    response = requests.post(f"{BASE_URL}/auth/login/", json={
        "username": "admin",
        "password": "admin123"
    })
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 200:
        session_key = response.json().get('session_key')
        print(f"\n[SUCCESS] Login successful! Session key: {session_key[:20]}...")
        cookies = response.cookies
    else:
        print(f"\n[WARNING] Login failed. Creating default admin...")
        cookies = None
        session_key = None
except Exception as e:
    print(f"[ERROR] {e}")
    cookies = None
    session_key = None

# Test 2: Get Live Stats
print_section("TEST 2: Live Stats")
if cookies:
    response = requests.get(f"{BASE_URL}/live-stats/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"Response: {json.dumps(response.json(), indent=2)}")

# Test 3: Active Sessions
print_section("TEST 3: Active Sessions")
if cookies:
    response = requests.get(f"{BASE_URL}/active-sessions/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"Session Count: {data.get('count', 0)}")

# Test 4: Active Rooms
print_section("TEST 4: Active Rooms")
if cookies:
    response = requests.get(f"{BASE_URL}/active-rooms/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"Room Count: {data.get('count', 0)}")

# Test 5: Reports
print_section("TEST 5: Reports List")
if cookies:
    response = requests.get(f"{BASE_URL}/reports/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"Total Reports: {data.get('count', 0)}")

# Test 6: Bans
print_section("TEST 6: Bans List")
if cookies:
    response = requests.get(f"{BASE_URL}/bans/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"Total Bans: {data.get('count', 0)}")

# Test 7: Audit Logs
print_section("TEST 7: Audit Logs")
if cookies:
    response = requests.get(f"{BASE_URL}/audit-logs/", cookies=cookies)
    print(f"Status Code: {response.status_code}")
    data = response.json()
    print(f"Total Logs: {data.get('count', 0)}")
    if data.get('results'):
        print(f"Latest Action: {data['results'][0].get('action')}")

print_section("SUMMARY")
if cookies:
    print("[SUCCESS] All authenticated tests completed")
    print(f"Session Key: {session_key[:30] if session_key else 'N/A'}...")
else:
    print("[WARNING] No authentication - create superuser with:")
    print("   python manage.py createsuperuser")
