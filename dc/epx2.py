def escalar(pixels):
    if not pixels or not pixels[0]:
        raise ValueError("Matriz vazia")
    lin = len(pixels)
    col = len(pixels[0])
    for i in range(lin):
        if len(pixels[i]) != col:
            raise ValueError("Matriz não retangular")
    if lin * col > 1000000:
        raise ValueError("Excedido limite de 1M pixels")
    novo = [[0] * (col * 2) for _ in range(lin * 2)]
    for i in range(lin):
        for j in range(col):
            B = pixels[i-1][j] if i > 0 else -1
            D = pixels[i][j-1] if j > 0 else -1
            E = pixels[i][j]
            F = pixels[i][j+1] if j + 1 < col else -1
            H = pixels[i+1][j] if i + 1 < lin else -1
            if B != H and D != F:
                novo[i*2][j*2] = D if D == B else E
                novo[i*2][j*2+1] = F if B == F else E
                novo[i*2+1][j*2] = D if D == H else E
                novo[i*2+1][j*2+1] = F if H == F else E
            else:
                novo[i*2][j*2] = E
                novo[i*2][j*2+1] = E
                novo[i*2+1][j*2] = E
                novo[i*2+1][j*2+1] = E
    return novo
