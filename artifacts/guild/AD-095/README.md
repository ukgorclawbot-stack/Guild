# AD-095: Add UI test for editing URLs + refresh flow

## Objective
- Validate URL normalization after refresh in the main UI.

## Outputs
- `AndroidApp/app/src/androidTest/java/com/aaroneous/MainActivityStatusFlowTest.kt`

## Dependencies
- AD-029

## Acceptance Tests
- Editing base URLs normalizes to http:// and refresh completes.

## Verification Commands
- `./gradlew :app:connectedDebugAndroidTest`

## Notes / Handoff
- Covered in `editingUrls_normalizesAfterRefresh`.
