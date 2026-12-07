
import tkinter as tk
from tkinter import ttk


class VentanaLogin:

    def __init__(self, raiz, controlador, al_iniciar_sesion):
        self.raiz = raiz
        self.controlador = controlador
        self.al_iniciar_sesion = al_iniciar_sesion

        self.raiz.title("Inicio de sesión")
        self.raiz.geometry("460x650")
        self.raiz.resizable(False, False)
        self.raiz.configure(bg="#17243A")

        self.usuario = tk.StringVar()
        self.password = tk.StringVar()
        self.mostrar_password = tk.BooleanVar(value=False)

        self._centrar_ventana()
        self._construir_interfaz()

        self.raiz.bind("<Return>", self._evento_enter)

    def _centrar_ventana(self):
        self.raiz.update_idletasks()

        ancho = 460
        alto = 850

        x = (self.raiz.winfo_screenwidth() - ancho) // 2
        y = (self.raiz.winfo_screenheight() - alto) // 2

        self.raiz.geometry(f"{ancho}x{alto}+{x}+{y}")

    def _construir_interfaz(self):
        contenedor = tk.Frame(
            self.raiz,
            bg="#17243A",
            padx=35,
            pady=30,
        )
        contenedor.pack(fill="both", expand=True)

        tk.Label(
            contenedor,
            text="SMULADOR DE S.O.",
            font=("Segoe UI", 23, "bold"),
            fg="white",
            bg="#17243A",
        ).pack(pady=(25, 5))

        tk.Label(
            contenedor,
            text="Sistema operativo virtual",
            font=("Segoe UI", 10),
            fg="#AAB8CA",
            bg="#17243A",
        ).pack()

        tarjeta = tk.Frame(
            contenedor,
            bg="white",
            padx=28,
            pady=25,
        )
        tarjeta.pack(fill="both", expand=True, pady=(30, 0))

        tk.Label(
            tarjeta,
            text="Bienvenido",
            font=("Segoe UI", 19, "bold"),
            fg="#17243A",
            bg="white",
        ).pack(pady=(5, 5))

        tk.Label(
            tarjeta,
            text="Inicia sesión para acceder al sistema",
            font=("Segoe UI", 9),
            fg="#68758A",
            bg="white",
        ).pack(pady=(0, 25))

        tk.Label(
            tarjeta,
            text="Usuario",
            font=("Segoe UI", 10, "bold"),
            fg="#26364D",
            bg="white",
        ).pack(anchor="w")

        self.entrada_usuario = tk.Entry(
            tarjeta,
            textvariable=self.usuario,
            font=("Segoe UI", 11),
            relief="solid",
            bd=1,
            bg="#F7F9FC",
        )
        self.entrada_usuario.pack(fill="x", ipady=9, pady=(6, 18))

        tk.Label(
            tarjeta,
            text="Contraseña",
            font=("Segoe UI", 10, "bold"),
            fg="#26364D",
            bg="white",
        ).pack(anchor="w")

        self.entrada_password = tk.Entry(
            tarjeta,
            textvariable=self.password,
            font=("Segoe UI", 11),
            relief="solid",
            bd=1,
            bg="#F7F9FC",
            show="*",
        )
        self.entrada_password.pack(fill="x", ipady=9, pady=(6, 8))

        tk.Checkbutton(
            tarjeta,
            text="Mostrar contraseña",
            variable=self.mostrar_password,
            command=self._alternar_password,
            bg="white",
            fg="#526176",
            activebackground="white",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 15))

        self.boton_login = tk.Button(
            tarjeta,
            text="INICIAR SESIÓN",
            command=self.iniciar_sesion,
            bg="#263B59",
            fg="white",
            activebackground="#344F73",
            activeforeground="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            pady=12,
        )
        self.boton_login.pack(fill="x", pady=(0, 10))

        self.mensaje = tk.Label(
            tarjeta,
            text="",
            font=("Segoe UI", 9),
            fg="#C0392B",
            bg="white",
            wraplength=290,
        )
        self.mensaje.pack(pady=(5, 0))

        tk.Label(
            contenedor,
            text="Hola te amo.",
            font=("Segoe UI", 8),
            fg="#AAB8CA",
            bg="#17243A",
        ).pack(pady=(15, 0))

        self.entrada_usuario.focus_set()


    def _alternar_password(self):
        self.entrada_password.configure(
            show="" if self.mostrar_password.get() else "*"
        )

    def _evento_enter(self, _evento=None):
        self.iniciar_sesion()

    def iniciar_sesion(self):
        username = self.usuario.get()
        password = self.password.get()

        try:
            usuario = self.controlador.autenticar(
                username,
                password,
            )
        except Exception as error:
            self.mensaje.configure(
                text=f"Error al consultar usuarios: {error}"
            )
            print(f"ERROR DE AUTENTICACIÓN: {error!r}")
            return

        if usuario is None:
            self.mensaje.configure(
                text="Usuario o contraseña incorrectos."
            )
            self.entrada_password.delete(0, tk.END)
            self.entrada_password.focus_set()
            return

        self.raiz.unbind("<Return>")

        for widget in self.raiz.winfo_children():
            widget.destroy()

        self.al_iniciar_sesion(usuario.to_public_dict())

