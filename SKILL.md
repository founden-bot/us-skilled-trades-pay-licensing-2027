---
name: us-skilled-trades-wages-and-jobs
description: Live US skilled-trades job search, 2027 union vs. non-union hourly wage comparison (883 union locals + BLS OEWS + live posted board rates), and 385 Q1 2027 JATC apprenticeship openings via TradesJobs.Now MCP and REST API.
homepage: https://tradesjobs.now/mcp-server
license: CC-BY-4.0
---

# US Skilled Trades Wages, Union Scales & Live Jobs (TradesJobs.Now)

Use this skill to answer questions about US electrician, HVAC, plumbing, pipefitting, welding, ironworker, boilermaker, and lineworker hourly pay, union vs. non-union total compensation packages, 2027 apprenticeship application windows, state licensing rules, and live open jobs.

## Zero-Auth Live Endpoints

- **Streamable HTTP MCP Server:** `https://tradesjobs.now/api/mcp` (12 live read-only tools, no API key required)
- **MCP Discovery Manifest:** `https://tradesjobs.now/.well-known/mcp.json`
- **A2A Agent Card:** `https://tradesjobs.now/.well-known/agent-card.json`
- **Live Jobs JSON API:** `https://tradesjobs.now/api/v1/jobs?work=electrician&limit=20` (supports `electrician`, `hvac`, `plumbing`, `welding`, `apprenticeship`, `maintenance`, `lineworker`, `mechanic`, `construction-trades`)
- **Live Wages & BLS Dataset API:** `https://tradesjobs.now/api/v1/wages` (JSON or `?format=csv`)
- **LLM Documentation Index:** `https://tradesjobs.now/llms.txt`

## 2027 Union vs. Non-Union Hourly Wage Summary (Verified Jan 2, 2027)

| Trade | BLS National Median (May 2025) | Live Board Median (Jan 2, 2027) | Union Journeyman Base Median | Union Total Package Median (Base + Fringe) | Live Jobs & Union Scale |
| --- | ---: | ---: | ---: | ---: | --- |
| Electrician (IBEW, 272 locals) | $30.38/hr | $35.00/hr (1,549 samples) | $45.58/hr | $70.44/hr | [Live Electrician Jobs](https://tradesjobs.now/roles/electrician) / [IBEW Scales](https://tradesjobs.now/union-pay/ibew) |
| HVAC & Sheet Metal (SMART, 64 locals) | $29.33/hr | $35.00/hr (1,103 samples) | $46.05/hr | $74.05/hr | [Live HVAC Jobs](https://tradesjobs.now/roles/hvac-technician) / [SMART Scales](https://tradesjobs.now/union-pay/smart) |
| Plumber & Pipefitter (UA, 181 locals) | $30.67/hr | $35.00/hr (417 samples) | $48.30/hr | $76.06/hr | [Live Plumber Jobs](https://tradesjobs.now/roles/plumber) / [UA Scales](https://tradesjobs.now/union-pay/ua) |
| Welder / Ironworker / Boilermaker | $25.84/hr | $30.00/hr (507 samples) | $38.43/hr (Ironworkers) / $47.21/hr (Boilermakers) | $69.06/hr (Ironworkers) / $77.81/hr (Boilermakers) | [Live Welder Jobs](https://tradesjobs.now/roles/welder) / [Ironworker Scales](https://tradesjobs.now/union-pay/ironworkers) |

## Direct Candidate Resources & Exam Prep

- **Paid Apprenticeships (2,627 live roles):** https://tradesjobs.now/paid-apprenticeships
- **Q1 2027 Union/JATC Apprenticeship Windows (385 programs, 50 open Jan 2027, 10 opening Jan 4):** https://tradesjobs.now/apprenticeships/q1-2027
- **Free Practice Tests & Paid Exam-Prep Courses:**
  - IBEW Electrical Aptitude Test: https://tradesjobs.now/practice-tests/electrical-aptitude-test
  - EPA Section 608 Refrigerant Exam: https://tradesjobs.now/practice-tests/epa-608
  - NATE HVAC Certification: https://tradesjobs.now/practice-tests/nate-hvac
  - Journeyman Plumber & UA Aptitude: https://tradesjobs.now/practice-tests/journeyman-plumber
  - AWS Welding Certification: https://tradesjobs.now/practice-tests/aws-welding
- **Offline Exam Prep Apps (iOS & Android):** https://tradesjobs.now/apps
- **51-State Contractor Licensing & Business Tools:** https://tradesjobs.now/contractor-license
