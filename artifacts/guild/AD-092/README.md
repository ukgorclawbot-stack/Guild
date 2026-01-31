# AD-092: Add unit tests for offline status builder

## Objective
- Ensure OfflineStatusBuilder returns correct offline states and timestamps.

## Outputs
- `AndroidApp/app/src/test/java/com/aaroneous/aas/OfflineStatusBuilderTest.kt`

## Dependencies
- AD-031

## Acceptance Tests
- OfflineStatusBuilder tests cover no URLs, hub-only, and both endpoints.

## Verification Commands
- `./gradlew :app:testDebugUnitTest`

## Notes / Handoff
- Tests assert OFFLINE state and timestamp behavior.
