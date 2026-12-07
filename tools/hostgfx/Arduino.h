// Minimal host stubs so src/face.cpp compiles on a PC (see tools/test_face_host.cpp)
#pragma once
#include <string>
#include <vector>
#include <stdint.h>
#include <math.h>
typedef std::string String;
#ifndef DEG_TO_RAD
#define DEG_TO_RAD 0.017453292519943295
#endif
