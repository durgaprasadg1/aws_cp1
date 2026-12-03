#!/usr/bin/env bash
# Usage: scripts/create_admin.sh <user-pool-id> <email>   (user must have registered + verified first)
set -euo pipefail
POOL="$1"; EMAIL="$2"
aws cognito-idp admin-add-user-to-group --user-pool-id "$POOL" --username "$EMAIL" --group-name ADMIN
echo "Done. $EMAIL must sign out and sign in again. Further admins: Admin > User Management > Role."
