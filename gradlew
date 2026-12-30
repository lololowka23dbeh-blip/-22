#!/usr/bin/env sh
set -eu
GRADLE_VERSION=8.8
BOOTSTRAP_DIR="${HOME}/.gradle/webcampose-bootstrap"
GRADLE_HOME="${BOOTSTRAP_DIR}/gradle-${GRADLE_VERSION}"
if [ ! -x "${GRADLE_HOME}/bin/gradle" ]; then
  mkdir -p "${BOOTSTRAP_DIR}"
  ZIP="${BOOTSTRAP_DIR}/gradle-${GRADLE_VERSION}-bin.zip"
  echo "Downloading Gradle ${GRADLE_VERSION} for the first build..."
  if command -v curl >/dev/null 2>&1; then
    curl -fL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o "${ZIP}"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "${ZIP}" "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip"
  else
    echo "Install curl or wget to bootstrap Gradle." >&2
    exit 1
  fi
  unzip -q -o "${ZIP}" -d "${BOOTSTRAP_DIR}"
  rm -f "${ZIP}"
fi
exec "${GRADLE_HOME}/bin/gradle" "$@"
