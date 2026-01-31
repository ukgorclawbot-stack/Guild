# AD-096: Add UI test for error detail text

## Objective
- Validate that error detail text renders correctly in the UI.

## Outputs
- `AndroidApp/app/src/androidTest/java/com/aaroneous/MainActivityStatusFlowTest.kt`

## Dependencies
- AD-032

## Acceptance Tests
- Error detail text includes gateway status/error code.

## Verification Commands
- `./gradlew :app:connectedDebugAndroidTest`

## Notes / Handoff
- Covered in `errorDetailText_showsGatewayFailureDetails`.
