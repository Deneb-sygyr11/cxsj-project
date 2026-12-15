cmake_minimum_required(VERSION 3.16)
project(pq_kem_tls_bench VERSION 1.0.0 LANGUAGES C)

# Generic C harness build for kem_bench (liboqs) and tls_bench (OpenSSL).
# The harnesses share src/common and output one unified JSONL/process schema.
# Build with scripts/build_bench.sh; see docs/BUILD.md.

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE "Release" CACHE STRING "Build type" FORCE)
endif()
set(CMAKE_C_FLAGS_RELEASE "-O2 -DNDEBUG")
set(CMAKE_C_FLAGS_DEBUG "-O0 -g")
add_compile_options(-Wall -Wextra)

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")

# Resolve the pinned toolchain. scripts/build_bench.sh passes:
#   -DOPENSSL_ROOT_DIR=/opt/pqbench/openssl-3.2.0-alpha2
#   -DLIBOQS_ROOT=/opt/pqbench/liboqs-0.7.2
# Both can also be supplied through the environment.
if(DEFINED ENV{OPENSSL_ROOT_DIR} AND NOT OPENSSL_ROOT_DIR)
  set(OPENSSL_ROOT_DIR "$ENV{OPENSSL_ROOT_DIR}")
endif()
if(DEFINED ENV{LIBOQS_ROOT} AND NOT LIBOQS_ROOT)
  set(LIBOQS_ROOT "$ENV{LIBOQS_ROOT}")
endif()

find_package(OpenSSL 3.2 REQUIRED)

# liboqs: accept either an installed CMake package or headers+library.
find_package(liboqs CONFIG QUIET)
if(TARGET OQS::oqs)
  set(PQB_LIBOQS_TARGET OQS::oqs)
else()
  find_path(LIBOQS_INCLUDE_DIR
    NAMES oqs/oqs.h
    HINTS "${LIBOQS_ROOT}" "$ENV{LIBOQS_ROOT}" ${CMAKE_PREFIX_PATH}
    PATH_SUFFIXES include)
  find_library(LIBOQS_LIBRARY
    NAMES oqs
    HINTS "${LIBOQS_ROOT}" "$ENV{LIBOQS_ROOT}" ${CMAKE_PREFIX_PATH}
    PATH_SUFFIXES lib lib64)
  if(NOT LIBOQS_INCLUDE_DIR OR NOT LIBOQS_LIBRARY)
    message(FATAL_ERROR
      "liboqs not found. Set LIBOQS_ROOT to the liboqs 0.7.2 install prefix "
      "(headers oqs/oqs.h and liboqs.so).")
  endif()
  add_library(pqb_oqs UNKNOWN IMPORTED)
  set_target_properties(pqb_oqs PROPERTIES
    IMPORTED_LOCATION "${LIBOQS_LIBRARY}"
    INTERFACE_INCLUDE_DIRECTORIES "${LIBOQS_INCLUDE_DIR}")
  set(PQB_LIBOQS_TARGET pqb_oqs)
endif()

# Ensure the built binaries load the pinned libraries, never same-SONAME
# system OpenSSL (system libssl.so.3 lacks OPENSSL_3.2.0).
set(PQB_RPATH "")
if(OPENSSL_ROOT_DIR)
  list(APPEND PQB_RPATH "${OPENSSL_ROOT_DIR}/lib64" "${OPENSSL_ROOT_DIR}/lib")
endif()
if(LIBOQS_ROOT)
  list(APPEND PQB_RPATH "${LIBOQS_ROOT}/lib" "${LIBOQS_ROOT}/lib64")
endif()
if(PQB_RPATH)
  set(CMAKE_BUILD_RPATH "${PQB_RPATH}")
  set(CMAKE_INSTALL_RPATH "${PQB_RPATH}")
  set(CMAKE_BUILD_WITH_INSTALL_RPATH ON)
endif()

find_package(Threads REQUIRED)
set(PQB_DL_LIBS ${CMAKE_DL_LIBS})

# Shared process metadata / timing helpers.
add_library(pqb_common STATIC
  src/common/bench_common.c
)
target_include_directories(pqb_common PUBLIC src/common)
target_compile_definitions(pqb_common PUBLIC _GNU_SOURCE)
target_link_libraries(pqb_common PUBLIC ${PQB_DL_LIBS})

# LD_PRELOAD allocation hook used only for memory-probe runs.
file(GLOB MEMCOUNT_SOURCES CONFIGURE_DEPENDS "src/memcount/*.c")
if(MEMCOUNT_SOURCES)
  add_library(memcount SHARED ${MEMCOUNT_SOURCES})
  set_target_properties(memcount PROPERTIES
    PREFIX "lib"
    OUTPUT_NAME "memcount"
    POSITION_INDEPENDENT_CODE ON)
  target_include_directories(memcount PUBLIC src/memcount)
  target_compile_definitions(memcount PRIVATE _GNU_SOURCE)
  target_link_libraries(memcount PRIVATE ${PQB_DL_LIBS})
endif()

# Generic KEM primitive harness.
file(GLOB KEM_SOURCES CONFIGURE_DEPENDS "src/kem_bench/*.c")
if(KEM_SOURCES)
  add_executable(kem_bench ${KEM_SOURCES})
  target_include_directories(kem_bench PRIVATE src/kem_bench)
  target_compile_definitions(kem_bench PRIVATE _GNU_SOURCE)
  target_link_libraries(kem_bench PRIVATE pqb_common ${PQB_LIBOQS_TARGET} OpenSSL::Crypto m)
else()
  message(STATUS "src/kem_bench/*.c not present yet; skipping kem_bench target")
endif()

# Generic TLS 1.3 harness.
file(GLOB TLS_SOURCES CONFIGURE_DEPENDS "src/tls_bench/*.c")
if(TLS_SOURCES)
  add_executable(tls_bench ${TLS_SOURCES})
  target_include_directories(tls_bench PRIVATE src/tls_bench)
  target_compile_definitions(tls_bench PRIVATE _GNU_SOURCE)
  target_link_libraries(tls_bench PRIVATE pqb_common OpenSSL::SSL OpenSSL::Crypto Threads::Threads m)
else()
  message(STATUS "src/tls_bench/*.c not present yet; skipping tls_bench target")
endif()

# Record the resolved build configuration for metadata / debugging.
file(WRITE "${CMAKE_BINARY_DIR}/build_config.txt"
  "cmake_version=${CMAKE_VERSION}\n"
  "build_type=${CMAKE_BUILD_TYPE}\n"
  "c_compiler=${CMAKE_C_COMPILER} ${CMAKE_C_COMPILER_VERSION}\n"
  "openssl_version=${OPENSSL_VERSION}\n"
  "openssl_root=${OPENSSL_ROOT_DIR}\n"
  "liboqs_root=${LIBOQS_ROOT}\n"
  "liboqs_include=${LIBOQS_INCLUDE_DIR}\n"
  "liboqs_library=${LIBOQS_LIBRARY}\n"
  "rpath=${PQB_RPATH}\n"
  "c_flags=${CMAKE_C_FLAGS} ${CMAKE_C_FLAGS_RELEASE}\n"
)

message(STATUS "PQ benchmark harness configuration:")
message(STATUS "  OpenSSL ${OPENSSL_VERSION} (${OPENSSL_ROOT_DIR})")
message(STATUS "  liboqs target: ${PQB_LIBOQS_TARGET}")
message(STATUS "  RPATH: ${PQB_RPATH}")
message(STATUS "  outputs: ${CMAKE_BINARY_DIR}/bin")
