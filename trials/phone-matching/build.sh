#!/bin/bash
# Builds page/match.mjs and page/match.wasm. Needs Emscripten 4.0.9 (emcmake, em++) and ninja on the PATH.
# OPENCV = the "opencv" folder inside the unpacked opencv-python 5.1.0.95 source archive from PyPI, the version the matcher runs on.
set -e
: "${OPENCV:?set OPENCV to the OpenCV source folder}"; HERE=$(cd "$(dirname "$0")" && pwd); B=${BUILD:-/tmp/phone-matching-build}; F="-O3 -msimd128 -fwasm-exceptions -sSUPPORT_LONGJMP=wasm"
if [ ! -f "$B/lib/libopencv_video.a" ]; then
  off=""; for x in WITH_ITT WITH_IPP WITH_OPENCL WITH_LAPACK WITH_EIGEN WITH_PTHREADS_PF WITH_TBB WITH_JPEG WITH_PNG WITH_TIFF WITH_WEBP WITH_AVIF WITH_OPENEXR WITH_OPENJPEG WITH_JASPER WITH_FFMPEG WITH_ADE WITH_QUIRC WITH_PROTOBUF \
    BUILD_SHARED_LIBS BUILD_TESTS BUILD_PERF_TESTS BUILD_EXAMPLES BUILD_opencv_apps BUILD_opencv_js BUILD_opencv_python3 CV_TRACE ENABLE_PIC; do off="$off -D$x=OFF"; done
  mkdir -p "$B"; (cd "$B" && emcmake cmake -G Ninja "$OPENCV" -DCMAKE_BUILD_TYPE=Release -DBUILD_LIST=core,imgproc,features,geometry,flann,video $off -DBUILD_ZLIB=ON -DCPU_BASELINE= -DCPU_DISPATCH= -DCV_ENABLE_INTRINSICS=ON "-DCMAKE_C_FLAGS=$F" "-DCMAKE_CXX_FLAGS=$F" && ninja)
fi
I="-I$B"; for m in core imgproc features geometry flann video; do I="$I -I$OPENCV/modules/$m/include"; done
em++ $F $I "$HERE/match.cpp" "$B"/lib/libopencv_{video,features,geometry,flann,imgproc,core}.a "$B"/3rdparty/lib/*.a -o "$HERE/page/match.mjs" -sMODULARIZE -sEXPORT_ES6 -sALLOW_MEMORY_GROWTH -sINITIAL_MEMORY=64MB -sMAXIMUM_MEMORY=1GB \
  -sENVIRONMENT=web,worker,node -sEXPORTED_RUNTIME_METHODS=HEAPU8,HEAPF64 -sEXPORTED_FUNCTIONS=_main,_malloc,_free -sFILESYSTEM=0
ls -l "$HERE/page"
