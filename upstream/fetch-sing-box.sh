#!/bin/sh
# 从 SagerNet 官方 release 拉取 sing-box 内核并校验 sha256（不经第三方镜像）
# 用法：./fetch-sing-box.sh [版本=1.14.9] [输出目录=.] [musl|glibc=musl]
set -eu
VER="${1:-1.14.9}"; OUT="${2:-.}"; LIB="${3:-musl}"
PKG="sing-box-${VER}-linux-arm64-${LIB}.tar.gz"
URL="https://github.com/SagerNet/sing-box/releases/download/v${VER}/${PKG}"
case "${PKG}" in
  sing-box-1.14.9-linux-arm64-musl.tar.gz)  SHA=798cc2578d0dc756e7f0326dad9c9ec50dcfe9257cbfcda3c2cb09899e66ed06 ;;
  sing-box-1.14.9-linux-arm64-glibc.tar.gz) SHA=fdbb1ee74dd3ae585a57fb906525231be74bf1d3e44de768d3e63e6e5a4cd22b ;;
  sing-box-1.14.9-linux-arm64.tar.gz)       SHA=4b5430e10694163a03abe0781213a4e1d9120394c21b65edcd6337d1b3a0d505 ;;
  *) SHA="" ;;
esac
cd "${OUT}"
echo "==> 下载 ${URL}"
curl -fL --retry 3 --max-time 600 -O "${URL}"
if [ -n "${SHA}" ]; then
  echo "==> 校验 sha256"
  echo "${SHA}  ${PKG}" | sha256sum -c -
else
  echo "==> 该版本未内置 sha256，请核对 release 页 digest"
fi
tar xzf "${PKG}"
BIN="${PKG%.tar.gz}/sing-box"
chmod +x "${BIN}"
echo "==> 完成：${BIN}"
"${BIN}" version
