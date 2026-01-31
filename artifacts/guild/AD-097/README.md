# AD-097: Add instrumentation test for offline banner

## Objective
- Ensure offline banner is shown when network is unavailable.

## Outputs
- `AndroidApp/app/src/androidTest/java/com/aaroneous/MainActivityStatusFlowTest.kt`

## Dependencies
- AD-084

## Acceptance Tests
- Offline banner text and summary state render when offline.

## Verification Commands
- `./gradlew :app:connectedDebugAndroidTest`

## Notes / Handoff
- Covered in `offlineBanner_showsOfflineMessage`.
