# statistics (issues/207): every result is CPython's to the last bit.
import random
import statistics as st

xs = [2.5, 0.1, 0.2, 0.3, 1e16, -1e16, 3.7]
print(st.mean(xs), st.fmean(xs), st.variance(xs), st.stdev(xs), st.pvariance(xs), st.pstdev(xs))
print(st.mean([0.1] * 10), st.stdev([0.1] * 10), st.variance([0.1, 0.1, 0.1]), st.mean([1.7e308, 1.7e308]))
print(st.median([3.0, 1.0, 2.0]), st.median([4.0, 1.0, 2.0, 3.5]), st.median_low([1, 3, 5, 7]), st.median_high([1, 3, 5, 7]))
print(st.median_grouped([1, 2, 2, 3, 4, 4, 4, 4, 4, 5]), st.median_grouped([52, 52, 53, 54], interval=2))
print(st.stdev([1, 2, 3, 4]), st.pstdev([10, 20, 35]), st.fmean([1, 2, 4]), st.fmean([85, 92, 83], weights=[1, 2, 3]))
print(st.mode("aabbb"), st.mode([1, 1, 2]), st.multimode("aabbc"), st.multimode([]) == [])
print(st.geometric_mean([54, 24, 36]), st.quantiles([1, 2, 3, 4, 5]), st.quantiles([1.5, 2.0, 9.0], n=3, method="inclusive"))
print(st.variance([1.0, 2.0, 4.5], 2.5), st.pvariance([1.0, 2.0, 4.5], mu=2.5))
a = [1, 2, 3, 4, 5, 6, 7, 8, 9]
b = [1, 2, 3, 1, 2, 3, 1, 2, 3]
print(st.covariance(a, b), st.correlation(a, b), st.correlation(a, a), st.correlation([3, 1, 2, 2], [1, 5, 9, 9], method="ranked"))
r = st.linear_regression([1971, 1975, 1979, 1982, 1983], [1, 2, 3, 4, 5])
print(r.slope, r.intercept, r)
print(st.linear_regression([1.5, 2.0, 3.0], [4.0, 5.0, 6.5], proportional=True))
random.seed(7)
for k in range(60):
    n = 2 + k % 9
    d = [random.uniform(-1, 1) * 10.0 ** random.randrange(-12, 12) for _ in range(n)]
    w = [random.random() for _ in range(n)]
    print(st.mean(d), st.variance(d), st.stdev(d), st.pstdev(d), st.fmean(d, w), st.covariance(d, w))


def attempt(f):
    try:
        f()
    except st.StatisticsError as e:
        print("StatisticsError", e)


attempt(lambda: st.mean([x for x in xs if x > 1e30]))
attempt(lambda: st.stdev([1.0]))
attempt(lambda: st.fmean([1.0], [0.0]))
attempt(lambda: st.fmean([1.0], [0.0, 1.0]))
attempt(lambda: st.correlation([1.0, 1.0], [2.0, 3.0]))
attempt(lambda: st.linear_regression([1.0, 1.0], [2.0, 3.0]))
