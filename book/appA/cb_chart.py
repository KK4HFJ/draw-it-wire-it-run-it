# A Chart with two lines. AddPoint adds to a line by number or by name.
import math, time

t0 = time.time()


def tmrSample_Timer(f):
    t = time.time() - t0
    f.chtTemp.AddPoint(68 + 2 * math.sin(t / 10), "Inside")
    f.chtTemp.AddPoint(40 + 8 * math.sin(t / 25), "Outside")
