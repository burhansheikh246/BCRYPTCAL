# Trump Venture Calculator v0.2

Files: main.py (UI) - calc.py (maths) - buildozer.spec - icon.png - presplash.jpg - test_calc.py

## Build (on your Linux machine, in this folder)
    rm -rf .buildozer/android/platform/build-*   # clean old arm builds
    buildozer android debug                     # quick test build -> bin/*.apk
    adb install -r bin/*.apk

If the old v0.1 is installed, uninstall it first (a different signing key refuses to update).

## Release build (recommended for the X9d; not flagged as "debuggable")
    keytool -genkeypair -v -keystore tvc.keystore -alias tvc -keyalg RSA -keysize 2048 -validity 10000
    export P4A_RELEASE_KEYSTORE=$PWD/tvc.keystore P4A_RELEASE_KEYALIAS=tvc
    export P4A_RELEASE_KEYSTORE_PASSWD=... P4A_RELEASE_KEYALIAS_PASSWD=...
    buildozer android release
    (keep tvc.keystore safe: you need the same one for every future update)

## If it still won't open on the X9d, grab the reason
    adb logcat -c ; adb shell am start -n org.openai.sandbox.trumpventurecalculator/org.kivy.android.PythonActivity
    adb logcat -d | grep -iE "python|kivy|AndroidRuntime|FATAL|SDL" | tail -60
The app also writes crash.log (Python errors) into its own data folder.

Test the maths on a PC (no Kivy needed):  python3 test_calc.py
