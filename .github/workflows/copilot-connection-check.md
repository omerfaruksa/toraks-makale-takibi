---
description: "Manually check whether Copilot authentication works in GitHub Actions."
on:
  workflow_dispatch:
permissions:
  contents: read
engine: copilot
max-turns: 1
max-ai-credits: 1
timeout-minutes: 5
tools:
  bash: false
  cli-proxy: false
  github: false
safe-outputs:
  create-issue: false
  threat-detection:
    report-as-issue: false
    max-ai-credits: 1
---

# Copilot connection check

This is a manual authentication check only. Do not read repository contents,
make network requests, change files, or publish anything. Respond with
`Copilot connection succeeded.` and finish.
