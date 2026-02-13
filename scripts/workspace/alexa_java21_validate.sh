#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DEFAULT_LIB_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
REPO_ROOT="${DEFAULT_REPO_ROOT}"
LIB_ROOT="${DEFAULT_LIB_ROOT}"
RUN_TESTS=1

for arg in "$@"; do
  case "${arg}" in
    --skip-tests)
      RUN_TESTS=0
      ;;
    --repo-root=*)
      REPO_ROOT="${arg#*=}"
      ;;
    --lib-root=*)
      LIB_ROOT="${arg#*=}"
      ;;
    *)
      LIB_ROOT="${arg}"
      ;;
  esac
done

ALEXA_REPO="${LIB_ROOT}/alexa-skills-kit-sdk-for-java"
DEFAULT_TOOLCHAIN_DIR="${HOME}/.cache/devlib-toolchains"
TOOLCHAIN_DIR="${TOOLCHAIN_DIR:-${DEFAULT_TOOLCHAIN_DIR}}"
JDK_DIR="${TOOLCHAIN_DIR}/temurin-21"
MAVEN_VERSION="${MAVEN_VERSION:-3.9.9}"
MAVEN_DIR="${TOOLCHAIN_DIR}/apache-maven-${MAVEN_VERSION}"
ARTIFACT_DIR="${REPO_ROOT}/artifacts/workspace"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG_FILE="${ARTIFACT_DIR}/alexa_java21_validation_${STAMP}.log"

mkdir -p "${TOOLCHAIN_DIR}" "${ARTIFACT_DIR}"

require_cmd() {
  local cmd="$1"
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "missing command: ${cmd}" >&2
    exit 2
  fi
}

download_extract() {
  local url="$1"
  local target="$2"
  local expected_prefix="$3"
  local tmp_tar
  local tmp_dir
  tmp_tar="$(mktemp)"
  tmp_dir="$(mktemp -d)"
  trap 'rm -f "${tmp_tar}"; rm -rf "${tmp_dir}"' RETURN

  curl -fsSL -o "${tmp_tar}" "${url}"
  tar -xzf "${tmp_tar}" -C "${tmp_dir}"

  local extracted
  extracted="$(find "${tmp_dir}" -mindepth 1 -maxdepth 1 -type d -name "${expected_prefix}*" | head -n 1)"
  if [[ -z "${extracted}" ]]; then
    echo "failed to extract ${expected_prefix} from ${url}" >&2
    exit 3
  fi

  rm -rf "${target}"
  mv "${extracted}" "${target}"
  rm -f "${tmp_tar}"
  rm -rf "${tmp_dir}"
  trap - RETURN
}

require_cmd curl
require_cmd tar
require_cmd find

if [[ ! -d "${ALEXA_REPO}/.git" ]]; then
  echo "missing repo: ${ALEXA_REPO}" >&2
  exit 2
fi

echo "alexa-java21-validation"
echo "repo_root: ${REPO_ROOT}"
echo "lib_root: ${LIB_ROOT}"
echo "alexa_repo: ${ALEXA_REPO}"
echo "toolchain_dir: ${TOOLCHAIN_DIR}"
echo "log: ${LOG_FILE}"
echo "run_tests: ${RUN_TESTS}"
echo

if [[ ! -x "${JDK_DIR}/bin/java" ]]; then
  echo "toolchain: installing jdk21 into ${JDK_DIR}"
  download_extract \
    "https://api.adoptium.net/v3/binary/latest/21/ga/linux/x64/jdk/hotspot/normal/eclipse?project=jdk" \
    "${JDK_DIR}" \
    "jdk-21"
else
  echo "toolchain: jdk21 present (${JDK_DIR})"
fi

if [[ ! -x "${MAVEN_DIR}/bin/mvn" ]]; then
  echo "toolchain: installing maven ${MAVEN_VERSION} into ${MAVEN_DIR}"
  download_extract \
    "https://archive.apache.org/dist/maven/maven-3/${MAVEN_VERSION}/binaries/apache-maven-${MAVEN_VERSION}-bin.tar.gz" \
    "${MAVEN_DIR}" \
    "apache-maven-${MAVEN_VERSION}"
else
  echo "toolchain: maven present (${MAVEN_DIR})"
fi

export JAVA_HOME="${JDK_DIR}"
export PATH="${MAVEN_DIR}/bin:${JAVA_HOME}/bin:${PATH}"
LEGACY_JAVA21_OPENS="--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.lang.reflect=ALL-UNNAMED --add-opens=java.base/java.io=ALL-UNNAMED --add-opens=java.base/java.time=ALL-UNNAMED --add-opens=java.base/java.security=ALL-UNNAMED --add-opens=java.base/java.math=ALL-UNNAMED --add-opens=java.base/java.util.concurrent=ALL-UNNAMED --add-opens=java.base/java.net=ALL-UNNAMED --add-opens=java.base/java.security.cert=ALL-UNNAMED"

{
  echo "java:"
  java -version
  echo
  echo "maven:"
  mvn -version
  echo
  echo "build: mvn -B -DskipTests package"
  (
    cd "${ALEXA_REPO}"
    mvn -B -DskipTests package
  )
  if [[ "${RUN_TESTS}" -eq 1 ]]; then
    echo
    echo "test_java_tool_options: ${LEGACY_JAVA21_OPENS}"
    if [[ -n "${JAVA_TOOL_OPTIONS:-}" ]]; then
      export JAVA_TOOL_OPTIONS="${LEGACY_JAVA21_OPENS} ${JAVA_TOOL_OPTIONS}"
    else
      export JAVA_TOOL_OPTIONS="${LEGACY_JAVA21_OPENS}"
    fi
    echo "build: mvn -B test"
    (
      cd "${ALEXA_REPO}"
      mvn -B test
    )
  else
    echo
    echo "build: test phase skipped (--skip-tests)"
  fi
} | tee "${LOG_FILE}"

echo
echo "validation_complete: yes"
echo "validation_log: ${LOG_FILE}"
