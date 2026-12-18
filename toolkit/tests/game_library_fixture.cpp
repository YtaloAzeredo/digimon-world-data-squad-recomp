extern "C" void report(const char *text);

void register_generated_code() { report("code"); }
#ifndef WITHOUT_VU
void register_generated_vu() { report("vu"); }
#endif
