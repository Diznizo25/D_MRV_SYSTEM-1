"""
Quick test script to verify the 3-role workflow implementation.
Run this after starting the DMRV server.
"""

import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_workflow():
    print("=" * 60)
    print("DMRV 3-Role Workflow Test")
    print("=" * 60)
    
    # Step 1: Login as NGO
    print("\n1. Logging in as NGO user...")
    response = requests.post(
        f"{BASE_URL}/token",
        data={"username": "ngo_user", "password": "any"}
    )
    if response.status_code == 200:
        ngo_token = response.json()["access_token"]
        print(f"✓ NGO token obtained: {ngo_token[:20]}...")
    else:
        print(f"✗ Failed to login as NGO: {response.status_code}")
        return
    
    # Step 2: Submit proof as NGO
    print("\n2. Submitting proof as NGO...")
    # Create a dummy file
    files = {"file": ("test_video.txt", b"Test video content", "text/plain")}
    data = {
        "farmer_id": "TestFarmer123",
        "latitude": "34.05",
        "longitude": "-118.25"
    }
    headers = {"Authorization": f"Bearer {ngo_token}"}
    
    response = requests.post(
        f"{BASE_URL}/submit-proof-async",
        files=files,
        data=data,
        headers=headers
    )
    
    if response.status_code == 200:
        submission = response.json()
        job_id = submission.get("job_id")
        print(f"✓ Submission created: {job_id}")
        print(f"  Message: {submission.get('message')}")
    else:
        print(f"✗ Failed to submit proof: {response.status_code}")
        print(f"  Response: {response.text}")
        return
    
    # Step 3: Login as Validator
    print("\n3. Logging in as Validator...")
    response = requests.post(
        f"{BASE_URL}/token",
        data={"username": "validator_user", "password": "any"}
    )
    if response.status_code == 200:
        validator_token = response.json()["access_token"]
        print(f"✓ Validator token obtained: {validator_token[:20]}...")
    else:
        print(f"✗ Failed to login as validator: {response.status_code}")
        return
    
    # Step 4: List pending submissions
    print("\n4. Listing pending submissions as Validator...")
    headers = {"Authorization": f"Bearer {validator_token}"}
    response = requests.get(
        f"{BASE_URL}/validator/submissions",
        headers=headers
    )
    
    if response.status_code == 200:
        submissions = response.json()
        print(f"✓ Found {submissions['count']} pending submission(s)")
        if submissions['count'] > 0:
            submission_id = submissions['submissions'][0]['id']
            print(f"  First submission ID: {submission_id}")
        else:
            print("  No pending submissions found")
            return
    else:
        print(f"✗ Failed to list submissions: {response.status_code}")
        return
    
    # Step 5: Validate submission
    print(f"\n5. Validating submission {submission_id}...")
    response = requests.post(
        f"{BASE_URL}/validator/validate/{submission_id}",
        headers=headers,
        json={"action": "approve", "notes": "Looks good!"}
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✓ Submission validated: {result['status']}")
        print(f"  Validator: {result['validator']}")
    else:
        print(f"✗ Failed to validate: {response.status_code}")
        print(f"  Response: {response.text}")
        return
    
    # Step 6: Send for analysis
    print(f"\n6. Sending submission {submission_id} for analysis...")
    response = requests.post(
        f"{BASE_URL}/validator/send_for_analysis/{submission_id}",
        headers=headers
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✓ Analysis triggered: {result['status']}")
        print(f"  Job ID: {result['job_id']}")
    else:
        print(f"✗ Failed to send for analysis: {response.status_code}")
        print(f"  Response: {response.text}")
        return
    
    # Step 7: Login as Admin
    print("\n7. Logging in as Admin...")
    response = requests.post(
        f"{BASE_URL}/token",
        data={"username": "admin_user", "password": "any"}
    )
    if response.status_code == 200:
        admin_token = response.json()["access_token"]
        print(f"✓ Admin token obtained: {admin_token[:20]}...")
    else:
        print(f"✗ Failed to login as admin: {response.status_code}")
        return
    
    # Step 8: Generate report as Admin
    print(f"\n8. Generating report for submission {submission_id}...")
    headers = {"Authorization": f"Bearer {admin_token}"}
    
    # Wait a bit for analysis to complete
    print("  Waiting 3 seconds for analysis to complete...")
    time.sleep(3)
    
    response = requests.get(
        f"{BASE_URL}/admin/report/{submission_id}",
        headers=headers
    )
    
    if response.status_code == 200:
        report = response.json()
        print(f"✓ Report generated:")
        print(f"  Farmer: {report['report']['farmer_id']}")
        print(f"  Status: {report['report']['status']}")
        print(f"  NDVI: {report['report']['ndvi']}")
        print(f"  Stage: {report['report']['stage']}")
    else:
        print(f"✗ Failed to generate report: {response.status_code}")
        print(f"  Response: {response.text}")
    
    # Step 9: Check farmer submissions as NGO (should not see video)
    print(f"\n9. Checking farmer submissions as NGO...")
    headers = {"Authorization": f"Bearer {ngo_token}"}
    response = requests.get(
        f"{BASE_URL}/api/farmer_submissions/TestFarmer123",
        headers=headers
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✓ Retrieved {len(result['submissions'])} submission(s)")
        if len(result['submissions']) > 0:
            sub = result['submissions'][0]
            print(f"  Status: {sub.get('status')}")
            print(f"  File URL: {sub.get('file_url')} (Should be None for NGO)")
            print(f"  Access Note: {sub.get('access_note', 'N/A')}")
    else:
        print(f"✗ Failed to get submissions: {response.status_code}")
    
    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)

if __name__ == "__main__":
    try:
        test_workflow()
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
