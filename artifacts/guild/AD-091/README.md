# AD-091: Add MockWebServer tests for HttpStatusRepository

## Objective
- Verify HttpStatusRepository behavior using MockWebServer-backed responses.

## Scope
- Unit tests covering HTTP success/error paths and headers.

## Outputs
- `AndroidApp/app/src/test/java/com/aaroneous/aas/HttpStatusRepositoryTest.kt`

## Dependencies
- AD-061

## Acceptance Tests
- MockWebServer tests validate health, HTTP errors, retries, and headers.

## Verification Commands
- `./gradlew :app:testDebugUnitTest`

## Notes / Handoff
- Tests use MockWebServer to assert response handling and headers.
