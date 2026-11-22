"""Ph2AI & Siebel CRM Visibility & AI Agent Integration Demo.

Demonstrates:
1. TRAINEE00 authenticates via Siebel REST and creates an Account.
2. TRAINEE00 reads and modifies their own Account.
3. TRAINEE01 queries the Account.
4. TRAINEE01 attempts an update, illustrating how Siebel REST visibility
   and permission boundaries are enforced and translated by Ph2AI into
   meaningful conversational explanations.
"""
import sys
import os
import json

# Ensure src is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from motabhai.siebel import SiebelClient, SiebelConfig, SiebelRestError

def run_demo():
    print("=" * 70)
    print("  Ph2AI <-> Siebel CRM REST Integration & Visibility Demo")
    print("=" * 70)

    config = SiebelConfig(
        base_url="https://127.0.0.1/siebel/v1.0/data/",
        host_header="siebelvm.shreejientserv.in",
        verify_ssl=False
    )
    client = SiebelClient(config)

    user0 = "TRAINEE00"
    pass0 = "TRAINEE00"
    user1 = "TRAINEE01"
    pass1 = "TRAINEE01"

    print(f"\n[Step 1] AI Command as {user0}: 'Create Account Alpha Telecom'")
    print("-" * 70)
    try:
        created = client.create_account(
            name="Alpha Telecom Ph2AI Demo",
            location="Bengaluru",
            description="Created by TRAINEE00 via Ph2AI agent command.",
            username=user0,
            password=pass0
        )
        account_id = created.get("items", {}).get("Id")
        print(f"-> SUCCESS: Siebel created Account record!")
        print(f"   ROW_ID: {account_id}")
        print(f"   Name:   {created.get('items', {}).get('Name')}")
        print(f"   Org:    {created.get('items', {}).get('Primary Organization')}")
    except SiebelRestError as e:
        print(f"-> FAILED: {e.explanation}")
        return

    print(f"\n[Step 2] AI Command as {user0}: Read back own Account ({account_id})")
    print("-" * 70)
    try:
        acct = client.get_account(account_id, fields="Id,Name,Location,Description", username=user0, password=pass0)
        print(f"-> SUCCESS: {user0} retrieved own account details:")
        print(f"   Name: {acct.get('Name')}, Location: {acct.get('Location')}")
    except SiebelRestError as e:
        print(f"-> FAILED: {e.explanation}")

    print(f"\n[Step 3] AI Command as {user1}: Query {user0}'s Account ({account_id})")
    print("-" * 70)
    try:
        acct_user1 = client.get_account(account_id, fields="Id,Name,Location,Description", username=user1, password=pass1)
        print(f"-> {user1} Query Result: Can view record.")
        print(f"   Name: {acct_user1.get('Name')}")
    except SiebelRestError as e:
        print(f"-> Visibility Enforcement: {e.explanation}")

    print(f"\n[Step 4] AI Command as {user1}: Attempting to update {user0}'s Account description")
    print("-" * 70)
    try:
        updated = client.update_account(
            account_id,
            {"Description": "Unauthorized update attempt by TRAINEE01 via Ph2AI."},
            username=user1,
            password=pass1
        )
        print("-> Result: Update succeeded.")
        print("   Note: Because TRAINEE01 currently has Siebel Administrator position/responsibility,")
        print("   Siebel allows full editing across records. To restrict TRAINEE01 to view-only,")
        print("   assign non-admin standard sales positions/responsibilities.")
    except SiebelRestError as e:
        print("-> BLOCKED BY SIEBEL SECURITY ENGINE:")
        print(f"   HTTP Status: {e.status_code}")
        print(f"   Siebel Error: {e.raw_error}")
        print("\n   [Ph2AI Conversational Response to Caller]:")
        print(f"   '{e.explanation}'")

    print("\n" + "=" * 70)
    print("Demo execution finished.")
    print("=" * 70)

if __name__ == "__main__":
    run_demo()
