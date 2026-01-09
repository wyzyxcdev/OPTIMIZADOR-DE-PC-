#!/usr/bin/env python3
"""
WyzyxOptimizer - Herramienta de optimización para Windows
Autor: @WYZYXC.DEV

Advertencia: Este script modifica el sistema (elimina archivos, cambia registro,
detiene servicios). Úsalo bajo tu propia responsabilidad y ejecútalo como
administrador. El script intenta elevarse si no tiene privilegios.
"""
import os
import sys
import shutil
import ctypes
import subprocess
import threading
import time
import traceback
from datetime import datetime, timedelta
try:
    import winreg
except Exception:
    winreg = None
try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except Exception:
    raise

APP_AUTHOR = "@WYZYXC.DEV"

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def run_as_admin():
    """Reinicia el script con privilegios de administrador."""
    if sys.platform != 'win32':
        return False
    params = ' '.join(['"%s"' % (arg,) for arg in sys.argv])
    try:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        return True
    except Exception:
        return False

def log(msg, ui_log=None):
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f"[{ts}] {msg}"
    print(line)
    if ui_log:
        try:
            ui_log.configure(state='normal')
            ui_log.insert(tk.END, line + '\n')
            ui_log.see(tk.END)
            ui_log.configure(state='disabled')
        except Exception:
            pass

def safe_rmtree(path, ui_log=None):
    """Elimina una carpeta de forma segura manejando excepciones."""
    try:
        if os.path.islink(path) or os.path.isfile(path):
            os.remove(path)
            log(f"Eliminado archivo: {path}", ui_log)
            return
        shutil.rmtree(path, ignore_errors=False)
        log(f"Eliminado carpeta: {path}", ui_log)
    except Exception as e:
        log(f"No se pudo eliminar {path}: {e}", ui_log)

def delete_temp_files(ui_log=None):
    """Borra archivos temporales de usuario y del sistema."""
    log("Iniciando limpieza de archivos temporales...", ui_log)
    temp_vars = ['TMP', 'TEMP', 'SYSTEMROOT']
    targets = set()
    try:
        # User temp
        user_temp = os.environ.get('TEMP') or os.environ.get('TMP')
        if user_temp:
            targets.add(user_temp)
        # Windows temp
        targets.add(r"C:\Windows\Temp")
        # System TEMP via environment
        system_temp = os.environ.get('SystemRoot')
        if system_temp:
            targets.add(os.path.join(system_temp, 'Temp'))
    except Exception:
        pass

    for t in targets:
        if not t:
            continue
        if os.path.exists(t):
            try:
                for entry in os.listdir(t):
                    full = os.path.join(t, entry)
                    # Evitar borrar ficheros críticos en caso de error de path
                    if os.path.abspath(full).startswith(os.path.abspath(os.path.expanduser('~'))):
                        safe_rmtree(full, ui_log)
                    else:
                        # también intentamos borrar archivos fuera del home (ej: C:\Windows\Temp)
                        safe_rmtree(full, ui_log)
            except Exception as e:
                log(f"Error limpiando {t}: {e}", ui_log)
    log("Limpieza de temporales completada.", ui_log)

def empty_recycle_bin(ui_log=None):
    """Vacía la papelera de reciclaje usando la API de Windows."""
    log("Vaciando la papelera de reciclaje...", ui_log)
    try:
        # SHEmptyRecycleBinW
        SHERB_NOCONFIRMATION = 0x00000001
        SHERB_NOPROGRESSUI = 0x00000002
        SHERB_NOSOUND = 0x00000004
        flags = SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
        log("Papelera vaciada.", ui_log)
    except Exception as e:
        log(f"No se pudo vaciar la papelera: {e}", ui_log)

def clear_prefetch(ui_log=None, older_than_days=0):
    """Limpia la carpeta Prefetch. Por seguridad, opcionalmente filtra por antigüedad."""
    pf = r"C:\Windows\Prefetch"
    log("Limpiando Prefetch...", ui_log)
    if not os.path.exists(pf):
        log("Prefetch no existe en este sistema.", ui_log)
        return
    cutoff = datetime.now() - timedelta(days=older_than_days)
    for f in os.listdir(pf):
        full = os.path.join(pf, f)
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(full))
            if older_than_days <= 0 or mtime < cutoff:
                os.remove(full)
                log(f"Eliminado prefetch: {full}", ui_log)
        except Exception as e:
            log(f"No se pudo eliminar {full}: {e}", ui_log)
    log("Prefetch limpiado.", ui_log)

def flush_dns(ui_log=None):
    log("Vaciando caché DNS...", ui_log)
    try:
        subprocess.run(['ipconfig', '/flushdns'], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log("Caché DNS vaciada.", ui_log)
    except Exception as e:
        log(f"Error vaciando DNS: {e}", ui_log)

def clear_windows_update_cache(ui_log=None):
    log("Limpiando cache de Windows Update...", ui_log)
    try:
        subprocess.run(['net', 'stop', 'wuauserv'], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        sd = os.path.join(os.environ.get('WINDIR', r"C:\Windows"), 'SoftwareDistribution', 'Download')
        if os.path.exists(sd):
            for e in os.listdir(sd):
                full = os.path.join(sd, e)
                try:
                    safe_rmtree(full, ui_log)
                except Exception as e:
                    log(f"No se pudo borrar {full}: {e}", ui_log)
        subprocess.run(['net', 'start', 'wuauserv'], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log("Cache de Windows Update limpiada.", ui_log)
    except Exception as e:
        log(f"Error limpiando Windows Update cache: {e}", ui_log)

def set_high_performance_powerplan(ui_log=None):
    """Activa el plan de energía 'High performance' para máximo rendimiento."""
    log("Activando plan de energía High Performance...", ui_log)
    try:
        guid = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'
        subprocess.run(['powercfg', '/S', guid], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log("Plan de energía establecido a High Performance (si disponible).", ui_log)
    except Exception as e:
        log(f"No se pudo cambiar plan de energía: {e}", ui_log)

def stop_and_disable_services(ui_log=None):
    """Detiene y deshabilita servicios que consumen recursos comunes."""
    log("Deteniendo y deshabilitando servicios poco necesarios para rendimiento...", ui_log)
    services = ['SysMain', 'WSearch', 'DiagTrack']
    for s in services:
        try:
            subprocess.run(['sc', 'stop', s], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(['sc', 'config', s, 'start=', 'disabled'], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            log(f"Intentado detener/deshabilitar servicio: {s}", ui_log)
        except Exception as e:
            log(f"No se pudo modificar servicio {s}: {e}", ui_log)
    log("Procesado de servicios completado.", ui_log)

def optimize_ssd(ui_log=None):
    """Lanza optimización (TRIM) para unidades SSD usando defrag /O."""
    log("Iniciando optimización de unidades (TRIM/defrag automático)...", ui_log)
    try:
        # Ejecutar optimización para todas las unidades fijas encontradas
        for drive in [d for d in os.listdir('/') if False]:
            pass
        # Usamos C: como objetivo principal por seguridad
        subprocess.run(['defrag', 'C:', '/O'], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log("Optimización de SSD solicitada (defrag /O).", ui_log)
    except Exception as e:
        log(f"Error optimizando SSD: {e}", ui_log)

def reduce_visual_effects(ui_log=None):
    """Reduce animaciones y efectos visuales comunes para mejorar respuesta."""
    log("Reduciendo efectos visuales (animaciones, sombras)...", ui_log)
    try:
        # Desactivar animaciones y efectos usando SystemParametersInfo
        SPI_SETMENUANIMATION = 0x1003
        SPI_SETDRAGFULLWINDOWS = 0x0025
        SPI_SETFONTSMOOTHING = 0x004B
        ctypes.windll.user32.SystemParametersInfoW(SPI_SETMENUANIMATION, 0, 0, 0)
        ctypes.windll.user32.SystemParametersInfoW(SPI_SETDRAGFULLWINDOWS, 0, 0, 0)
        ctypes.windll.user32.SystemParametersInfoW(SPI_SETFONTSMOOTHING, 0, 0, 0)
        log("Efectos visuales reducidos (algunas configuraciones aplicadas).", ui_log)
    except Exception as e:
        log(f"No se pudieron ajustar efectos visuales: {e}", ui_log)

def restart_system(ui_log=None, delay=5):
    log(f"Reiniciando el sistema en {delay} segundos...", ui_log)
    try:
        subprocess.run(['shutdown', '/r', f'/t', str(delay)], check=False)
    except Exception as e:
        log(f"Error solicitando reinicio: {e}", ui_log)

def disable_xbox_game_bar(ui_log=None):
    """Intenta desactivar Xbox Game Bar mediante claves de registro y detener servicios comunes."""
    log("Intentando desactivar Xbox Game Bar y Game DVR...", ui_log)
    try:
        # Claves comunes para GameDVR/AppCapture
        if winreg:
            try:
                # HKCU GameDVR
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\GameDVR") as k:
                    winreg.SetValueEx(k, 'AppCaptureEnabled', 0, winreg.REG_DWORD, 0)
                    winreg.SetValueEx(k, 'GameDVR_Enabled', 0, winreg.REG_DWORD, 0)
                # HKCU GameConfigStore
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"System\\GameConfigStore") as k2:
                    winreg.SetValueEx(k2, 'GameDVR_Enabled', 0, winreg.REG_DWORD, 0)
                log("Registry de GameDVR actualizado (HKCU).", ui_log)
            except Exception as e:
                log(f"No se pudo actualizar HKCU registry: {e}", ui_log)
            # HKLM intento (puede requerir privilegios de administrador)
            try:
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\\Microsoft\\PolicyManager\\default\\ApplicationManagement\\AllowGameDVR") as k3:
                    winreg.SetValueEx(k3, 'value', 0, winreg.REG_DWORD, 0)
                log("Registry de GameDVR actualizado (HKLM).", ui_log)
            except Exception as e:
                log(f"No se pudo actualizar HKLM registry: {e}", ui_log)
        else:
            log("winreg no disponible; no se tocará el registro.", ui_log)

        # Detener servicios que pueden estar relacionados (ignoramos errores)
        services = ['XblAuthManager', 'XblGameSave', 'GamingServices', 'XboxGipSvc']
        for s in services:
            try:
                subprocess.run(['sc', 'stop', s], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                log(f"Intentado detener servicio: {s}", ui_log)
            except Exception as e:
                log(f"No se pudo detener servicio {s}: {e}", ui_log)

        log("Intento de desactivación de Xbox Game Bar completado.", ui_log)
    except Exception as e:
        log(f"Error durante desactivación Xbox Game Bar: {e}\n{traceback.format_exc()}", ui_log)

def disable_startup_shortcuts(ui_log=None):
    log("Limpiando carpeta de inicio (Startup)...", ui_log)
    try:
        startup_user = os.path.join(os.environ.get('APPDATA', ''), r'Microsoft\Windows\Start Menu\Programs\Startup')
        if os.path.exists(startup_user):
            bak = os.path.join(startup_user, 'WYZYX_BACKUP')
            os.makedirs(bak, exist_ok=True)
            for f in os.listdir(startup_user):
                full = os.path.join(startup_user, f)
                if os.path.isfile(full) and not f.startswith('WYZYX'):
                    try:
                        shutil.move(full, os.path.join(bak, f))
                        log(f"Movido {full} -> {bak}", ui_log)
                    except Exception as e:
                        log(f"No se pudo mover {full}: {e}", ui_log)
        log("Carpeta de inicio procesada.", ui_log)
    except Exception as e:
        log(f"Error limpiando startup: {e}", ui_log)

def run_all(selected_tasks, ui_log=None, progress_var=None):
    total = len(selected_tasks)
    done = 0
    def step():
        nonlocal done
        if progress_var:
            progress_var['value'] = int((done/total)*100)
        root = None
    for task in selected_tasks:
        try:
            if task == 'temp':
                delete_temp_files(ui_log)
            elif task == 'recycle':
                empty_recycle_bin(ui_log)
            elif task == 'prefetch':
                clear_prefetch(ui_log)
            elif task == 'dns':
                flush_dns(ui_log)
            elif task == 'wu':
                clear_windows_update_cache(ui_log)
            elif task == 'xbox':
                disable_xbox_game_bar(ui_log)
            elif task == 'power':
                set_high_performance_powerplan(ui_log)
            elif task == 'svc':
                stop_and_disable_services(ui_log)
            elif task == 'visual':
                reduce_visual_effects(ui_log)
            elif task == 'trim':
                optimize_ssd(ui_log)
            elif task == 'startup':
                disable_startup_shortcuts(ui_log)
            done += 1
            if progress_var:
                progress_var['value'] = int((done/total)*100)
        except Exception as e:
            log(f"Error ejecutando tarea {task}: {e}", ui_log)

def worker(selected_tasks, ui_log, progress_bar, go_button, restart_after=False):
    try:
        log("=== Inicio de optimización ===", ui_log)
        run_all(selected_tasks, ui_log, progress_bar)
        log("=== Optimización finalizada ===", ui_log)
        try:
            if restart_after:
                # Preguntar antes de reiniciar
                if messagebox.askyesno('WyzyxOptimizer', f'Optimización completada.\nAutor: {APP_AUTHOR}\n\n¿Desea reiniciar el equipo ahora?'):
                    restart_system(ui_log, delay=5)
            else:
                messagebox.showinfo('WyzyxOptimizer', f'Optimización completada.\nAutor: {APP_AUTHOR}')
        except Exception:
            log(f"Optimización completada. Autor: {APP_AUTHOR}", ui_log)
    except Exception as e:
        log(f"Error en worker: {e}\n{traceback.format_exc()}", ui_log)
    finally:
        try:
            go_button.configure(state='normal')
            progress_bar['value'] = 100
        except Exception:
            pass

def build_gui():
    root = tk.Tk()
    # Asegurar que la ventana se muestre al frente en casos donde quede detrás
    try:
        root.lift()
        root.attributes('-topmost', True)
        root.after(50, lambda: root.attributes('-topmost', False))
    except Exception:
        pass
    root.title('Wyzyx Optimizer - @WYZYXC.DEV')
    root.geometry('780x520')

    frm_top = ttk.Frame(root, padding=10)
    frm_top.pack(fill='x')

    lbl = ttk.Label(frm_top, text='Wyzyx Optimizer - Herramienta de limpieza y optimización', font=('Segoe UI', 14, 'bold'))
    lbl.pack(side='left')

    lbl_author = ttk.Label(frm_top, text=f'Autor: {APP_AUTHOR}', foreground='gray')
    lbl_author.pack(side='right')

    frm_opts = ttk.Labelframe(root, text='Tareas disponibles', padding=10)
    frm_opts.pack(fill='x', padx=10, pady=6)

    var_temp = tk.BooleanVar(value=True)
    var_recycle = tk.BooleanVar(value=True)
    var_prefetch = tk.BooleanVar(value=False)
    var_dns = tk.BooleanVar(value=True)
    var_wu = tk.BooleanVar(value=True)
    var_xbox = tk.BooleanVar(value=True)
    var_power = tk.BooleanVar(value=False)
    var_services = tk.BooleanVar(value=False)
    var_visual = tk.BooleanVar(value=False)
    var_trim = tk.BooleanVar(value=False)
    var_startup = tk.BooleanVar(value=False)
    var_restart = tk.BooleanVar(value=False)

    ttk.Checkbutton(frm_opts, text='Borrar archivos temporales (%TEMP%, Windows\\Temp)', variable=var_temp).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Vaciar Papelera de reciclaje', variable=var_recycle).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Limpiar Prefetch (opcional)', variable=var_prefetch).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Vaciar caché DNS', variable=var_dns).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Limpiar cache de Windows Update', variable=var_wu).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Desactivar Xbox Game Bar / Game DVR', variable=var_xbox).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Activar plan de energía High Performance', variable=var_power).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Detener/deshabilitar servicios (SysMain, WSearch, DiagTrack)', variable=var_services).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Reducir efectos visuales (animaciones)', variable=var_visual).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Optimizar SSD/Unidades (TRIM / defrag)', variable=var_trim).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Desactivar accesos directos de Inicio (mover a backup)', variable=var_startup).pack(anchor='w')
    ttk.Checkbutton(frm_opts, text='Reiniciar el equipo al terminar', variable=var_restart).pack(anchor='w')

    frm_run = ttk.Frame(root, padding=10)
    frm_run.pack(fill='x')

    progress = ttk.Progressbar(frm_run, orient='horizontal', length=400, mode='determinate')
    progress.pack(side='left', padx=4)

    txt_log = tk.Text(root, height=14, state='disabled')
    txt_log.pack(fill='both', expand=True, padx=10, pady=6)

    def on_go():
        tasks = []
        if var_temp.get(): tasks.append('temp')
        if var_recycle.get(): tasks.append('recycle')
        if var_prefetch.get(): tasks.append('prefetch')
        if var_dns.get(): tasks.append('dns')
        if var_wu.get(): tasks.append('wu')
        if var_xbox.get(): tasks.append('xbox')
        if var_power.get(): tasks.append('power')
        if var_services.get(): tasks.append('svc')
        if var_visual.get(): tasks.append('visual')
        if var_trim.get(): tasks.append('trim')
        if var_startup.get(): tasks.append('startup')

        if not tasks:
            messagebox.showwarning('WyzyxOptimizer', 'Selecciona al menos una tarea.')
            return
        go_btn.configure(state='disabled')
        threading.Thread(target=worker, args=(tasks, txt_log, progress, go_btn, var_restart.get()), daemon=True).start()

    go_btn = ttk.Button(frm_run, text='Go', command=on_go)
    go_btn.pack(side='right', padx=6)

    ttk.Label(root, text='Registro de acciones:').pack(anchor='w', padx=12)

    return root

def main():
    if sys.platform != 'win32':
        print('Este script está diseñado para Windows.')
        return
    if not is_admin():
        # Evitar mostrar un prompt modal que puede quedar detrás de otras ventanas
        # para que la GUI siempre pueda abrirse. Informamos por consola.
        print('Advertencia: no tiene privilegios de administrador. Algunas tareas pueden requerir ejecutar el programa como Administrador.')

    root = build_gui()
    root.mainloop()

if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
