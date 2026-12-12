import os
import json
import time
from pathlib import Path
from typing import Union

try:
    import ctypes
    from ctypes import wintypes
    import ctypes.wintypes as wintypes
    
    # Windows-specific definitions
    kernel32 = ctypes.windll.kernel32
    INVALID_HANDLE_VALUE = -1
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    
    def processo_vivo(pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if handle == INVALID_HANDLE_VALUE:
                return False
            exit_code = wintypes.DWORD()
            result = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            kernel32.CloseHandle(handle)
            if not result:
                return False
            return exit_code.value == STILL_ACTIVE
        except Exception:
            return False

except (ImportError, AttributeError):  # Linux/Deck: ctypes sem windll
    # POSIX implementation
    def processo_vivo(pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True


class TravaUnica:
    def __init__(self, caminho: Union[str, Path]):
        self.caminho = Path(caminho)
        self._adquirida = False

    def adquirir(self) -> bool:
        if self._adquirida:
            return True
            
        try:
            fd = os.open(self.caminho, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                data = {"pid": os.getpid(), "desde": time.time()}
                os.write(fd, json.dumps(data).encode())
            finally:
                os.close(fd)
            self._adquirida = True
            return True
        except FileExistsError:
            # Arquivo já existe, tentar ler e verificar se o processo está vivo
            try:
                content = self.caminho.read_text()
                data = json.loads(content)
                pid = data.get("pid")
                if not isinstance(pid, int) or not processo_vivo(pid):
                    # Processo morto ou dados inválidos, tentar remover e criar novamente
                    try:
                        self.caminho.unlink()
                    except Exception:
                        pass  # Ignorar erro ao remover
                    return self.adquirir()  # Tentar novamente
                else:
                    # Processo vivo, não podemos adquirir
                    return False
            except Exception:
                # JSON inválido, tentar remover e criar novamente
                try:
                    self.caminho.unlink()
                except Exception:
                    pass  # Ignorar erro ao remover
                return self.adquirir()  # Tentar novamente
        except Exception:
            return False

    def liberar(self) -> bool:
        if not self._adquirida:
            return True
            
        try:
            if self.caminho.exists():
                content = self.caminho.read_text()
                data = json.loads(content)
                pid = data.get("pid")
                if pid == os.getpid():
                    self.caminho.unlink()
                    self._adquirida = False
                    return True
                else:
                    # Não é a mesma instância que adquiriu
                    return False
            else:
                self._adquirida = False
                return True
        except Exception:
            return False

    def __enter__(self):
        return self.adquirir()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.liberar()
