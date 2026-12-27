// Only depth compatibility changes. The caller retains its original mass handling.
float gate42(float donor, float target, int level) {
    if (donor < 0.) return 0.;
    if (min(donor,target) == 0.) return 1.;
    float z = (log(donor)-log(target))/(.03*float(level));
    return exp(-.5*z*z);
}
