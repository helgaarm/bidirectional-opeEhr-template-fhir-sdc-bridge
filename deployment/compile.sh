#!/bin/sh
# No precompiled bridge classes or dependency discovery.
set -eu
compile() {
    java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 -encoding UTF-8 "$@"
}
compile -cp "$(cat core.cp)" -d bridge-classes src/*.java
compile -cp "$(cat sdk.cp)" -d sdk-classes ValidateComposition.java
find bridge-classes sdk-classes -exec touch -d @0 {} +
touch -d @0 .
