cmake_minimum_required(VERSION 3.18)
project(seismic_processing LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -march=native")

option(SP_WITH_OPENMP "OpenMP parallelism" ON)
option(SP_WITH_FFTW   "FFTW (required for FK/Radon)" ON)
option(SP_WITH_CUDA   "CUDA kernels (future; MX350 = sm_61)" OFF)

add_library(sp_core
  src/dataset.cpp
  src/panel_io.cpp
  src/semblance.cpp
)
target_include_directories(sp_core PUBLIC include)
target_compile_options(sp_core PRIVATE -Wall -Wextra)

if(SP_WITH_OPENMP)
  find_package(OpenMP)
  if(OpenMP_CXX_FOUND)
    target_link_libraries(sp_core PUBLIC OpenMP::OpenMP_CXX)
  endif()
endif()

if(SP_WITH_FFTW)
  find_library(FFTW3F_LIB fftw3f)
  find_path(FFTW3_INC fftw3.h)
  if(FFTW3F_LIB AND FFTW3_INC)
    target_compile_definitions(sp_core PUBLIC SP_HAVE_FFTW)
    target_include_directories(sp_core PUBLIC ${FFTW3_INC})
    target_link_libraries(sp_core PUBLIC ${FFTW3F_LIB})
    message(STATUS "FFTW found: ${FFTW3F_LIB}")
  else()
    message(STATUS "FFTW not found (sudo apt install libfftw3-dev) — FK/Radon disabled")
  endif()
endif()

if(SP_WITH_CUDA)
  enable_language(CUDA)
  set(CMAKE_CUDA_ARCHITECTURES 61)   # MX350 (Pascal); add the architecture of the NPAD GPUs
endif()

foreach(app sp_info sp_semblance)
  add_executable(${app} apps/${app}.cpp)
  target_link_libraries(${app} PRIVATE sp_core)
endforeach()
