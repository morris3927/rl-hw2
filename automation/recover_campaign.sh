#!/usr/bin/env bash
# Run on the Mac, from the RL workspace. Does not modify the remote experiment.
set -e
HW2_CAMPAIGN_NAME="${1:-}"
if [ -z "$HW2_CAMPAIGN_NAME" ]; then
  HW2_CAMPAIGN_NAME="$(ssh -o BatchMode=yes 192.168.1.6 'basename "$(cat ~/rl_hw2/latest_campaign.txt)"')"
fi
case "$HW2_CAMPAIGN_NAME" in
  campaign-[0-9]*-[0-9]*) ;;
  *) echo 'Expected campaign-YYYYMMDD-HHMMSS' >&2; exit 2 ;;
esac
mkdir -p "hw2/experiments/$HW2_CAMPAIGN_NAME"
rsync -a --partial --progress \
  "192.168.1.6:rl_hw2/runs/$HW2_CAMPAIGN_NAME/" \
  "hw2/experiments/$HW2_CAMPAIGN_NAME/"
