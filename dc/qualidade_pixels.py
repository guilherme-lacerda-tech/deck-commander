import math


def comparar(a: bytes, b: bytes) -> dict:
    if not a or not b or len(a) != len(b):
        raise ValueError
    n = len(a)
    mse = sum((a[i] - b[i]) ** 2 for i in range(n)) / n
    psnr = None if mse == 0 else 10 * math.log10(255 * 255 / mse)
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2
    mu_a = sum(a) / n
    mu_b = sum(b) / n
    var_a = sum((a[i] - mu_a) ** 2 for i in range(n)) / n
    var_b = sum((b[i] - mu_b) ** 2 for i in range(n)) / n
    cov_ab = sum((a[i] - mu_a) * (b[i] - mu_b) for i in range(n)) / n
    denominator = (mu_a ** 2 + mu_b ** 2 + C1) * (var_a + var_b + C2)
    if denominator == 0:
        ssim_global = 1.0
    else:
        ssim_global = ((2 * mu_a * mu_b + C1) * (2 * cov_ab + C2)) / denominator
    return dict(mse=mse, psnr=psnr, ssim_global=ssim_global)


def aprovar(a: bytes, b: bytes, min_psnr=30, min_ssim=.95) -> bool:
    r = comparar(a, b)
    if r['psnr'] is None:
        return r['ssim_global'] >= min_ssim
    return r['psnr'] >= min_psnr and r['ssim_global'] >= min_ssim
