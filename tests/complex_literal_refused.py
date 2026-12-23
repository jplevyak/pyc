# issues/231: pyc has no complex type. The literal was read as a float, so
# this printed 1.0 where CPython prints (-1+0j).
print(1j * 1j)
