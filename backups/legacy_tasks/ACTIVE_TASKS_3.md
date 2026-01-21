# Active Tasks (AndroidApp)

| ID | Priority | Title | Depends On | Status | Assignee | Created | Updated |
|:---|:---|:---|:---|:---|:---|:---|:---|
| AD-001 | High | Add Gradle wrapper and verify scaffold builds | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-002 | High | Implement API client to AAS/MyFortress | AD-001 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-003 | Medium | Add instrumentation smoke tests | AD-001 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-004 | Medium | Add CI pipeline (Gradle lint/test/build) | AD-001 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-005 | Medium | Add basic UI for status/health from AAS/MyFortress | AD-002 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-006 | Low | Add Android/Gradle .gitignore | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-007 | Low | Add module proguard rules file | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-008 | Low | Add base color resources for theme | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-009 | Low | Add shared spacing dimens | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-010 | Medium | Add network security config for local dev | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-011 | High | Update manifest with internet/exported config | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-012 | Medium | Expand string resources (labels + base URL) | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-013 | Medium | Refresh activity layout for status screen | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-014 | Medium | Enable viewBinding for XML layout wiring | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-015 | High | Replace Compose placeholder with XML + viewBinding | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-016 | Medium | Add AAS config constants | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-017 | Medium | Add AAS endpoint builder helpers | AD-016 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-018 | Medium | Add URL normalization helper | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-019 | Medium | Add health status data model | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-020 | Medium | Add status repository interface | AD-019 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-021 | Medium | Add fake repository for stub data | AD-020 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-022 | Medium | Wire status repository into MainActivity | AD-021 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-023 | Medium | Add unit test for UrlUtils | AD-018 | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-024 | Low | Add Android goals doc | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-025 | Low | Add API contracts doc + README refresh | - | done | Android Agent | 2026-01-11 | 2026-01-11 |
| AD-026 | High | Align MyFortress health endpoint with contract (/health) | AD-002 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-027 | High | Add separate hub/gateway base URL config with persistence | AD-026 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-028 | High | Replace status strings with structured status model | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-029 | Medium | Add hub/gateway base URL inputs to status screen | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-030 | Medium | Add status display mapping with color-coded text | AD-028 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-031 | Medium | Add offline detection for refresh flow | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-032 | Medium | Add error detail line for status failures | AD-028 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-033 | Medium | Add refresh in-progress state handling | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-034 | Medium | Add unit tests for endpoint builders | AD-026 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-035 | Medium | Add unit tests for status mapping | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-036 | Medium | Expand URL normalization tests (scheme/blank) | AD-018 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-037 | Low | Update instrumentation smoke test for new fields | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-038 | Low | Update string resources for status labels + hints | AD-012 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-039 | Low | Add status color resources for UI | AD-008 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-040 | Low | Add NetworkUtils helper for connectivity checks | AD-031 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-041 | Low | Update API contract docs for base URLs/endpoints | AD-025 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-042 | Low | Update README with in-app base URL config note | AD-025 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-043 | Low | Add gateway base URL default for local dev | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-044 | Low | Add error formatting string + UI label | AD-032 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-045 | Low | Add status code-aware healthy label | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-046 | High | Add inline base URL validation + disable refresh on invalid input | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-047 | Medium | Migrate base URL persistence to DataStore | AD-027 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-048 | Medium | Add clear buttons for base URL inputs | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-049 | Medium | Add swipe-to-refresh gesture | AD-033 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-050 | High | Add periodic auto-refresh with interval selector | AD-033 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-051 | Low | Add elapsed time since last refresh | AD-033 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-052 | Medium | Add status icons beside hub/gateway labels | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-053 | Medium | Add copy-to-clipboard actions for base URLs | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-054 | Low | Add paste-from-clipboard shortcut for inputs | AD-029 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-055 | Medium | Add helper text describing URL format | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-056 | Low | Add reset-to-defaults action for URLs | AD-029 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-057 | Medium | Add settings screen for URLs and refresh options | AD-029 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-058 | Low | Add navigation to settings from main screen | AD-057 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-059 | Low | Tune light theme status colors for accessibility | AD-030 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-060 | Low | Add dark theme status color mapping | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-061 | High | Replace HttpURLConnection with OkHttp client | AD-028 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-062 | Medium | Add request logging with correlation ID | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-063 | Medium | Add retry with backoff for transient errors | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-064 | Medium | Add per-endpoint timeout configuration | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-065 | Medium | Add MyFortress API key header support | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-066 | Medium | Add Hub auth token header support | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-067 | Medium | Add user agent header with app version | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-068 | Low | Add gzip accept header for requests | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-069 | Medium | Add optional TLS pinning configuration | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-070 | Medium | Enforce HTTPS-only for release builds | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-071 | Medium | Allow cleartext traffic only in debug builds | AD-070 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-072 | Low | Expand base URL validation for IPv6/localhost | AD-046 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-073 | Medium | Detect captive portal/network without internet | AD-031 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-074 | Medium | Add explicit status for DNS failures | AD-061 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-075 | Medium | Add mock server support for dev builds | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-076 | High | Add status history log (last 20 checks) | AD-033 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-077 | Medium | Persist status history locally | AD-076 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-078 | Medium | Add simple success/failure chart | AD-077 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-079 | Medium | Track per-endpoint last checked timestamp | AD-033 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-080 | Medium | Track last error timestamp per endpoint | AD-032 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-081 | Medium | Add status summary banner | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-082 | Low | Add expandable detail section | AD-081 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-083 | Medium | Surface response code detail in UI | AD-028 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-084 | Medium | Add offline mode message | AD-031 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-085 | Low | Add pause auto-refresh toggle | AD-050 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-086 | Medium | Add notifications for status changes | AD-076 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-087 | Medium | Add WorkManager for periodic checks | AD-086 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-088 | Medium | Add quick tile or widget for status | AD-087 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-089 | Low | Add shareable status snapshot | AD-076 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-090 | Low | Add export logs to file | AD-062 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-091 | High | Add MockWebServer tests for HttpStatusRepository | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-092 | Medium | Add unit tests for offline status builder | AD-031 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-093 | Medium | Add tests for status display mapping errors | AD-030 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-094 | Medium | Add tests for AasConfig defaults | AD-026 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-095 | Medium | Add UI test for editing URLs + refresh flow | AD-029 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-096 | Medium | Add UI test for error detail text | AD-032 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-097 | Medium | Add instrumentation test for offline banner | AD-084 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-098 | Low | Add screenshot tests for main screen | AD-029 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-099 | Medium | Add lint baseline and enforce lint | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-100 | Medium | Add ktlint or detekt for Kotlin style | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-101 | Medium | Add unified Gradle task for lint + test | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-102 | Low | Add JaCoCo coverage report | AD-101 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-103 | Medium | Add contract smoke test against local services | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-104 | Low | Add CI cache for Gradle dependencies | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-105 | Medium | Add tests for invalid URL validation | AD-046 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-106 | Medium | Add concurrency test to prevent double refresh | AD-033 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-107 | Low | Add unit test for URL scheme enforcement | AD-036 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-108 | Medium | Add tests for StatusDisplayMapper defaults | AD-035 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-109 | Low | Add UI test for disabled refresh while loading | AD-033 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-110 | Low | Add accessibility checks to UI tests | AD-095 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-111 | High | Add versioning strategy for release builds | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-112 | High | Add release signing config template | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-113 | Medium | Add product flavors (dev/stage/prod) | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-114 | Medium | Add BuildConfig fields for base URLs | AD-113 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-115 | Medium | Review proguard rules for networking | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-116 | Medium | Enable shrink/obfuscation for release | AD-112 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-117 | Low | Customize APK output naming | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-118 | Medium | Add GitHub Actions cache for build | AD-104 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-119 | Medium | Add CI job for connected tests | AD-003 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-120 | Low | Add release checklist documentation | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-121 | Medium | Gate CI on lint + unit tests | AD-099 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-122 | Low | Add Gradle wrapper validation in CI | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-123 | Medium | Add optional build scan config | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-124 | Low | Add reproducible build config | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-125 | Medium | Add dependency update automation | AD-004 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-126 | Medium | Update docs for structured status model | AD-028 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-127 | Low | Add troubleshooting guide for connectivity | AD-031 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-128 | Medium | Document MyFortress API key usage | AD-065 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-129 | Medium | Add onboarding setup screen | AD-029 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-130 | Low | Add About dialog with version info | AD-111 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-131 | Low | Update app icon for AAS branding | AD-008 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-132 | Medium | Add localization scaffolding | AD-038 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-133 | Low | Add string lint for hardcoded text | AD-100 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-134 | Medium | Add analytics opt-in toggle | AD-057 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-135 | Medium | Add privacy policy placeholder | AD-134 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-136 | Medium | Add error log export and sharing | AD-090 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-137 | Medium | Add /system/info display from MyFortress | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-138 | Medium | Add /snapshot summary view | AD-061 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-139 | Medium | Add UI for MyFortress API key entry | AD-065 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-140 | Medium | Add UI for Hub auth token entry | AD-066 | done | Codex | 2026-01-11 | 2026-01-11 |
| AD-141 | Low | Add configuration import/export | AD-057 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-142 | Low | Add QA runbook for release validation | AD-120 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-143 | Medium | Add demo mode with seeded status data | AD-021 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-144 | Low | Add status color legend in UI | AD-030 | queued | - | 2026-01-11 | 2026-01-11 |
| AD-145 | Medium | Add notification channels for alerts | AD-086 | queued | - | 2026-01-11 | 2026-01-11 |
