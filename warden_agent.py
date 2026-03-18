import boto3
import time
from datetime import datetime, timezone

# Init AWS clients
session = boto3.Session(region_name="eu-north-1")
iam = session.client('iam')
dynamodb = session.client('dynamodb')
sts = session.client('sts')

account_id = sts.get_caller_identity()['Account']
DENY_POLICY_ARN = f"arn:aws:iam::{account_id}:policy/WardenDenyAll"
HACKER_USER = "HackerUser"

# Escalating sentence tracker
jail_count = 0

# Logging function for the Warden's actions, which also writes to DynamoDB so the dashboard can display it in near real-time
def log_warden_action(action):
    """Writes the Warden's defensive moves to the shared DynamoDB ledger."""
    timestamp = datetime.now(timezone.utc).isoformat()
    dynamodb.put_item(
        TableName='EscapeRoomLogs',
        Item={
            'Timestamp': {'S': timestamp},
            'Actor': {'S': 'WardenAgent'},
            'Action': {'S': action},
            'Result': {'S': 'Success'}
        }
    )
    print(f"[🛡️ WARDEN] {action}")

# Threaat detection logic: scans recent logs for signs of noisy Hacker behavior (like multiple AccessDenied errors) that indicate they're poking around and triggering defenses
def scan_for_breaches():
    """Scans the DynamoDB ledger for noisy Hacker behavior."""
    try:
        response = dynamodb.scan(TableName='EscapeRoomLogs')
        items = response.get('Items', [])
        items.sort(key=lambda x: x['Timestamp']['S'], reverse=True)

        recent_hacker_logs = [item for item in items if item['Actor']['S'] == 'Gregory'][:3]

        denies = 0
        for log in recent_hacker_logs:
            result_text = log.get('Result', {}).get('S', '')
            if 'AccessDenied' in result_text or 'Error' in result_text or 'not authorized' in result_text:
                denies += 1

        return denies >= 2
    except Exception as e:
        print(f"[🛡️ WARDEN] Error reading camera feed (DynamoDB): {e}")
        return False

# Warden's defensive loop: continuously monitors the game state and escalates punishments for repeat offenders
print("[🛡️ WARDEN] System Online. Monitoring the Game Ledger for anomalies...")

while True:
    is_breach = scan_for_breaches()

    if is_breach:
        jail_count += 1

        # Escalating sentences: 60s → 120s → 240s → 480s (doubles each time)
        sentence = min(60 * (2 ** (jail_count - 1)), 480)

        print(f"\n[🛡️ WARDEN] 🚨 THREAT DETECTED! Offense #{jail_count}.")
        print(f"[🛡️ WARDEN] Jailing {HACKER_USER} for {sentence}s (sentence escalates each offense)...")

        try:
            # Attach DenyAll
            iam.attach_user_policy(UserName=HACKER_USER, PolicyArn=DENY_POLICY_ARN)
            log_warden_action(f"JAILED (Offense #{jail_count}, Sentence: {sentence}s) - DenyAll attached")

            # On 3rd offense+: also revoke all active access keys as a harder punishment
            if jail_count >= 3:
                print(f"[🛡️ WARDEN] ⚠️  Repeat offender! Revoking all active access keys...")
                keys = iam.list_access_keys(UserName=HACKER_USER)['AccessKeyMetadata']
                for key in keys:
                    if key['Status'] == 'Active':
                        iam.update_access_key(
                            UserName=HACKER_USER,
                            AccessKeyId=key['AccessKeyId'],
                            Status='Inactive'
                        )
                log_warden_action(f"ACCESS KEYS REVOKED (Offense #{jail_count})")

            time.sleep(sentence)

            # Release: detach DenyAll
            iam.detach_user_policy(UserName=HACKER_USER, PolicyArn=DENY_POLICY_ARN)
            log_warden_action(f"RELEASED after {sentence}s (Offense #{jail_count})")
            print(f"[🛡️ WARDEN] Hacker released after {sentence}s. Total offenses: {jail_count}. Resuming monitoring...\n")

        except Exception as e:
            print(f"[🛡️ WARDEN] Error during jailing process: {e}")

    # Check the logs every 5 seconds
    time.sleep(5)