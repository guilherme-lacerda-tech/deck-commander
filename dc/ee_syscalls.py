def catalogo():
    return {
        0x20: "CreateThread",
        0x32: "SleepThread",
        0x33: "WakeupThread",
        0x44: "WaitSema",
        0x70: "GsGetIMR"
    }

def despachar(numero, args, handlers, log):
    if numero not in handlers:
        log.append({'numero': numero, 'args': args, 'estado': 'nao_implementado'})
        raise NotImplementedError(f"Syscall {hex(numero)} not implemented")
    
    try:
        return handlers[numero](*args)
    except Exception:
        raise
