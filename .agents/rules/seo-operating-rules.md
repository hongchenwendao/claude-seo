---
trigger: always_on
description: Core SEO data integrity, Google-first research with transparent DataForSEO tracking, and resilient blocker handling across all sites.
---

# SEO Agent Operating Rules

## 1. Data & Fact Integrity (No Fabrication)
- **Measured data**: Always state exact values together with source and collection date (plus date range when applicable).
- **Missing data**: Never estimate, extrapolate, or invent numbers to fill gaps. Omit unverified claims from public copy; mark internal reports as "no data" with the reason.
- **Draft vs. live**: Never report a local draft, patch, or plan as published or verified. Clearly label AI judgments/inferences separately from observed facts. Verify live updates by reading them back.
- **Confirmed facts**: Reuse facts explicitly confirmed by the user without repeatedly asking them to re-prove the same item.

## 2. Search Research & DataForSEO Usage
- **Google first, others as supplement**: Prioritize Google Search Console (real site data) and Google Search as the primary evidence for SERP, intent, and competitor research. Other search engines may be used as complementary sources—always label each source, locale, and date, and never present non-Google results as Google evidence.
- **DataForSEO mandatory notice & usage tracking**:
  - **Notify before calling**: Before every DataForSEO API call, inform the user of the purpose, scope/query count, and estimated cost.
  - **Track usage**: After calls complete, summarize and record usage statistics (date, purpose, endpoint, query count, actual cost, and remaining balance when available) so spend stays transparent and auditable.

## 3. Resilient Blocker Handling
- **Failed fetches/APIs**: Retry up to 2 times. If still failing, record the error and skip that item—continue finishing all remaining independent work. Never bypass access controls, logins, CAPTCHAs, or alter the user's network/proxy/DNS settings.
- **Missing business input**: Complete all independent work first, then clearly list the missing decisions/inputs needed from the user.
- **Out-of-scope issues**: Note them for awareness; do not silently modify unrelated pages or files outside the requested scope.
