#!/bin/sh
# Builds stegtexthider.apk with Ubuntu's Android tools. No Gradle or Google SDK needed:
#   sudo apt install aapt apksigner zipalign dalvik-exchange android-sdk-platform-23 default-jdk-headless
set -eu
cd "$(dirname "$0")"
JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
OUT=build
KEY="${STEG_KEYSTORE:-$HOME/.android/stegtexthider-debug.keystore}"
# "android" is for local test builds. A release key has its own password.
export STEG_KEYSTORE_PASSWORD="${STEG_KEYSTORE_PASSWORD:-android}"
version=$(sed -n 's/^version = "\(.*\)"/\1/p' ../pyproject.toml)
code=$(echo "$version" | awk -F. '{print $1 * 10000 + $2 * 100 + $3}')
rm -rf "$OUT"
mkdir -p "$OUT/gen" "$OUT/classes" "$OUT/assets"
sed "s/@VERSION@/$version/; s/@CODE@/$code/" AndroidManifest.xml >"$OUT/AndroidManifest.xml"
python3 page.py "$OUT/assets"
aapt package -f -m -J "$OUT/gen" -M "$OUT/AndroidManifest.xml" -S res -I "$JAR"
javac -nowarn -encoding utf-8 -source 8 -target 8 -classpath "$JAR" -d "$OUT/classes" $(find src "$OUT/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=26 --output="$OUT/classes.dex" "$OUT/classes"
aapt package -f -M "$OUT/AndroidManifest.xml" -S res -A "$OUT/assets" -I "$JAR" -F "$OUT/unaligned.apk"
(cd "$OUT" && aapt add unaligned.apk classes.dex >/dev/null)
zipalign -f 4 "$OUT/unaligned.apk" "$OUT/aligned.apk"
if [ ! -f "$KEY" ]; then
    mkdir -p "$(dirname "$KEY")"
    keytool -genkeypair -keystore "$KEY" -storepass:env STEG_KEYSTORE_PASSWORD -keypass:env STEG_KEYSTORE_PASSWORD \
        -alias stegtexthider -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=stegtexthider"
fi
apksigner sign --ks "$KEY" --ks-pass env:STEG_KEYSTORE_PASSWORD --out "$OUT/stegtexthider.apk" "$OUT/aligned.apk"
apksigner verify "$OUT/stegtexthider.apk"
echo "Built android/$OUT/stegtexthider.apk"
