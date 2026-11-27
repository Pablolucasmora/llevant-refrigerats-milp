# TR1 - Entrega final (modelo PLEM con las ampliaciones 1 a 4)
# Metodos Cuantitativos de Organizacion Industrial - UPV
# Llevant Refrigerats: plan de aprovisionamiento, produccion y ventas de lunes a viernes
# Grupo: Pablo Lucas Mora, Joaquin Serena Morales, Miguel Gil Jimenez
#
# Ampliaciones incluidas (acumulativas):
#   A1 Demanda diferida
#   A2 Turno extraordinario en la linea de elaboracion
#   A3 Vida util de los componentes lacteos
#   A4 Mantenimiento de la instalacion de tratamiento termico
#
# Ejecucion:
#   python modelo.py                       -> caso base + validacion + graficos + experimentos
#   SOLVER=appsi_highs python modelo.py    -> lo mismo con HiGHS (sin licencia de Gurobi)
# Los ficheros .tab estan en la carpeta 'data' junto a este fichero
# (los de los experimentos en las subcarpetas data/Exp1 y data/Exp2).

from pyomo.environ import *
import os

SOLVER = os.environ.get('SOLVER', 'gurobi')   # si no hay gurobi: 'glpk', 'cbc' o 'appsi_highs'
HACER_GRAFICOS = True        # guarda las figuras en la carpeta 'figuras'
HACER_EXPERIMENTOS = True    # resuelve los escenarios de las experimentaciones 1 y 2

m = AbstractModel('TR1_Llevant_Refrigerats_final')

# =============================================================================
# INDICES
# =============================================================================
m.T = Set()   # dias, del 1 (lunes) al 5 (viernes)
m.C = Set()   # componentes: 1 base magra, 2 fraccion grasa
m.I = Set()   # ingredientes: 1 concentrado proteico, 2 fruta, 3 base aromatica, 4 agua
m.B = Set()   # bebidas: 1 Origen, 2 Pro, 3 Fruta
m.M = Set()   # canales: 1 comprometido, 2 oportunidad
m.S = Set()   # camiones: 1 pequeno, 2 mediano
m.V = Set()   # (A3) vida util restante del componente (0, 1, 2 dias)
m.K = Set()   # (A4) numero de mantenimientos en la semana (0, 1, 2, 3)

# =============================================================================
# PARAMETROS
# =============================================================================

# leche y linea de recepcion
m.capl = Param()              # kg/h que procesa la linea
m.hl = Param(m.T)             # horas de la linea cada dia
m.vlmax = Param()             # lo maximo que acepta el gestor al dia

# camiones de la cooperativa
m.capcam = Param(m.S)         # kg que lleva un camion lleno
m.cc = Param(m.S)             # coste de cada camion

# componentes y tratamiento termico
m.r = Param(m.C)              # kg de componente por kg de leche
m.tt = Param(m.C, m.K)        # (A4) horas de tratamiento por kg si se hacen k mantenimientos
m.ht = Param(m.T)             # horas de tratamiento disponibles

# ingredientes
m.di = Param(m.I, m.T)        # disponibilidad diaria

# recetas (en tanto por uno, no en %)
m.cmin = Param(m.C, m.B)
m.cmax = Param(m.C, m.B)
m.imin = Param(m.I, m.B)
m.imax = Param(m.I, m.B)

# linea de elaboracion de bebidas
m.ncm = Param(m.T)            # max. de bebidas distintas por dia
m.lm = Param(m.B)             # lote minimo si se fabrica la bebida
m.tsu = Param(m.B)            # horas de preparacion de la linea
m.tp = Param(m.B)             # horas por kg elaborado
m.capprod = Param()           # horas normales de la linea cada dia

# almacen
m.ic0 = Param(m.C)            # stock inicial de componentes
m.ib0 = Param(m.B)            # stock inicial de bebidas
m.ec = Param(m.C)             # unidades que ocupa 1 kg de componente
m.eb = Param(m.B)             # unidades que ocupa 1 kg de bebida
m.capalm = Param()            # capacidad de la camara

# ventas (A1: vmax pasa a ser la demanda del dia)
m.vmin = Param(m.B, m.M, m.T)     # parte de la demanda que hay que servir el mismo dia
m.vmax = Param(m.B, m.M, m.T)     # demanda del dia

# precios y costes
m.pl = Param()                # lo que paga el gestor por la leche (eur/kg)
m.cl = Param()                # compra de leche a la cooperativa (eur/kg)
m.cpl = Param()               # procesar leche (eur/kg)
m.cdl = Param()               # tirar leche sobrante (eur/kg)
m.ct = Param(m.C)             # tratamiento termico (eur/kg)
m.ci = Param(m.I)             # compra de ingredientes (eur/kg)
m.cac = Param()               # guardar componentes una noche (eur/kg)
m.cab = Param()               # guardar bebidas una noche (eur/kg)
m.pv = Param(m.B, m.M)        # precio de venta de cada bebida por canal (eur/kg)
m.csu = Param(m.B)            # coste de preparar la linea para cada bebida (eur)

# (A1) demanda diferida
m.pdif = Param(m.B)           # parte maxima de la demanda diaria que se puede diferir
m.cdif = Param(m.B)           # penalizacion por kg diferido y dia (eur/kg.dia)

# (A2) turno extraordinario
m.he = Param()                # horas extra que da un turno
m.ntm = Param()               # turnos maximos en la semana
m.che = Param()               # coste de un turno (eur)

# (A3) vida util
m.vm = Param()                # vida util minima para poder usar un componente (dias)
m.vc = Param(m.C)             # vida util al salir del tratamiento (dias)
m.cdes = Param(m.C)           # coste de eliminar componente caducado (eur/kg)

# (A4) mantenimiento
m.hm = Param()                # horas que se para el tratamiento por cada mantenimiento
m.cm = Param()                # coste de cada mantenimiento (eur)
m.MQCK = Param()              # cota superior (M) de lo que se trata en un dia (kg)

# =============================================================================
# VARIABLES
# =============================================================================
m.QA = Var(m.T, bounds=(0, None))                    # leche comprada
m.QL = Var(m.T, bounds=(0, None))                    # leche procesada
m.VL = Var(m.T, bounds=(0, None))                    # leche vendida al gestor
m.DL = Var(m.T, bounds=(0, None))                    # leche que sobra (excedente)
m.QD = Var(m.T, bounds=(0, None))                    # perdidas del proceso
m.QC = Var(m.C, m.T, bounds=(0, None))               # componente obtenido (y tratado) ese dia
m.IC = Var(m.C, m.V, m.T, bounds=(0, None))          # (A3) stock de componente con vida v al final del dia
m.QCB = Var(m.C, m.V, m.B, m.T, bounds=(0, None))    # (A3) componente con vida v que va a cada bebida
m.W = Var(m.C, m.V, m.T, bounds=(0, None))           # (A3) componente con vida v eliminado
m.QI = Var(m.I, m.T, bounds=(0, None))               # ingrediente comprado
m.QIB = Var(m.I, m.B, m.T, bounds=(0, None))         # ingrediente que va a cada bebida
m.QB = Var(m.B, m.T, bounds=(0, None))               # bebida fabricada
m.IB = Var(m.B, m.T, bounds=(0, None))               # stock de bebida al final del dia
m.VB = Var(m.B, m.M, m.T, bounds=(0, None))          # ventas por bebida, canal y dia
m.DD = Var(m.B, m.M, m.T, bounds=(0, None))          # (A1) demanda pendiente al final del dia
m.QCK = Var(m.C, m.T, m.K, bounds=(0, None))         # (A4) componente tratado con el programa k
m.NC = Var(m.S, m.T, within=NonNegativeIntegers)     # camiones de cada tipo
m.YB = Var(m.B, m.T, within=Binary)                  # 1 si se fabrica la bebida b ese dia
m.YT = Var(m.T, within=Binary)                       # (A2) 1 si hay turno extra ese dia
m.YM = Var(m.T, within=Binary)                       # (A4) 1 si hay mantenimiento ese dia
m.YF = Var(m.K, within=Binary)                       # (A4) 1 si se eligen k mantenimientos en la semana

# =============================================================================
# EXPRESIONES
# separamos ingresos y costes por dia para poder consultarlos luego
# =============================================================================

# ingresos: ventas de bebidas + leche vendida al gestor
def ingresos_rule(m, t):
    return (sum(m.pv[b, mm] * m.VB[b, mm, t] for b in m.B for mm in m.M)
            + m.pl * m.VL[t])
m.Ingresos = Expression(m.T, rule=ingresos_rule)

# aprovisionamiento: leche comprada + camiones
def coste_aprov_rule(m, t):
    return (m.cl * m.QA[t]
            + sum(m.cc[s] * m.NC[s, t] for s in m.S))
m.CosteAprov = Expression(m.T, rule=coste_aprov_rule)

# costes de produccion: procesar, excedente, tratamiento, ingredientes y preparaciones
def coste_operacion_rule(m, t):
    return (m.cpl * m.QL[t]
            + m.cdl * m.DL[t]
            + sum(m.ct[c] * m.QC[c, t] for c in m.C)
            + sum(m.ci[i] * m.QI[i, t] for i in m.I)
            + sum(m.csu[b] * m.YB[b, t] for b in m.B))
m.CosteOperacion = Expression(m.T, rule=coste_operacion_rule)

# coste de lo que se queda en la camara por la noche (A3: componentes de cualquier vida util)
def coste_almacenamiento_rule(m, t):
    return (m.cac * sum(m.IC[c, v, t] for c in m.C for v in m.V)
            + m.cab * sum(m.IB[b, t] for b in m.B))
m.CosteAlmacen = Expression(m.T, rule=coste_almacenamiento_rule)

# (A1) penalizacion: cada kg pendiente al final del dia es un dia de retraso
def coste_diferida_rule(m, t):
    return sum(m.cdif[b] * m.DD[b, mm, t] for b in m.B for mm in m.M)
m.CosteDiferida = Expression(m.T, rule=coste_diferida_rule)

# (A2) turnos extraordinarios
def coste_turno_rule(m, t):
    return m.che * m.YT[t]
m.CosteTurno = Expression(m.T, rule=coste_turno_rule)

# (A3) eliminacion de componentes caducados
def coste_caducado_rule(m, t):
    return sum(m.cdes[c] * m.W[c, v, t] for c in m.C for v in m.V)
m.CosteCaducado = Expression(m.T, rule=coste_caducado_rule)

# (A4) mantenimientos
def coste_mant_rule(m, t):
    return m.cm * m.YM[t]
m.CosteMant = Expression(m.T, rule=coste_mant_rule)

def total_rule(m):
    return sum(m.Ingresos[t] - m.CosteAprov[t] - m.CosteOperacion[t] - m.CosteAlmacen[t]
               - m.CosteDiferida[t] - m.CosteTurno[t] - m.CosteCaducado[t] - m.CosteMant[t]
               for t in m.T)
m.Total = Expression(rule=total_rule)

# OBJETIVO: max beneficio
def Objetivo_rule(m):
    return m.Total
m.obj = Objective(rule=Objetivo_rule, sense=maximize)

# =============================================================================
# RESTRICCIONES
# =============================================================================

# ---------------- leche, camiones y linea de recepcion ----------------

# R1 la leche comprada se procesa, se vende al gestor o sobra
def R1_rule(m, t):
    return m.QL[t] + m.VL[t] + m.DL[t] == m.QA[t]
m.R1 = Constraint(m.T, rule=R1_rule)

# R2 capacidad de la linea (kg/h * horas)
def R2_rule(m, t):
    return m.QL[t] <= m.capl * m.hl[t]
m.R2 = Constraint(m.T, rule=R2_rule)

# R3 el gestor admite como mucho vlmax
def R3_rule(m, t):
    return m.VL[t] <= m.vlmax
m.R3 = Constraint(m.T, rule=R3_rule)

# R16 la leche llega en camiones llenos
def R16_rule(m, t):
    return m.QA[t] == sum(m.capcam[s] * m.NC[s, t] for s in m.S)
m.R16 = Constraint(m.T, rule=R16_rule)

# ---------------- componentes y tratamiento termico ----------------

# R4 componentes que salen de la leche procesada
def R4_rule(m, c, t):
    return m.QC[c, t] == m.r[c] * m.QL[t]
m.R4 = Constraint(m.C, m.T, rule=R4_rule)

# R5 perdidas (lo que no sale como componente)
def R5_rule(m, t):
    return m.QD[t] == m.QL[t] - sum(m.QC[c, t] for c in m.C)
m.R5 = Constraint(m.T, rule=R5_rule)

# R6 (A4) horas de tratamiento termico: el tiempo por kg depende del programa k
# elegido y cada mantenimiento quita hm horas ese dia
def R6_rule(m, t):
    return (sum(m.tt[c, k] * m.QCK[c, t, k] for c in m.C for k in m.K)
            <= m.ht[t] - m.hm * m.YM[t])
m.R6 = Constraint(m.T, rule=R6_rule)

# R28 (A4) lo tratado cada dia se reparte entre los programas de mantenimiento
def R28_rule(m, c, t):
    return m.QC[c, t] == sum(m.QCK[c, t, k] for k in m.K)
m.R28 = Constraint(m.C, m.T, rule=R28_rule)

# R29 (A4) solo se puede tratar con los tiempos del programa k si se elige ese programa
def R29_rule(m, c, t, k):
    return m.QCK[c, t, k] <= m.MQCK * m.YF[k]
m.R29 = Constraint(m.C, m.T, m.K, rule=R29_rule)

# R30 (A4) se elige un unico programa de mantenimiento para toda la semana
def R30_rule(m):
    return sum(m.YF[k] for k in m.K) == 1
m.R30 = Constraint(rule=R30_rule)

# R31 (A4) los dias con mantenimiento suman el numero de mantenimientos del programa
# (como YM es binaria, como mucho hay uno al dia)
def R31_rule(m):
    return sum(m.YM[t] for t in m.T) == sum(k * m.YF[k] for k in m.K)
m.R31 = Constraint(rule=R31_rule)

# ---------------- inventario de componentes con vida util (A3) ----------------

# R7 (A3) inventario de componentes por vida util restante
# lo que hay el dia t con vida v = lo que quedo ayer con vida v+1 (pierde un dia por la noche)
#                                  + lo tratado hoy, que tiene la vida maxima vc
#                                  + el stock inicial el lunes, que tambien tiene la vida maxima
# y se reparte entre: usarlo en bebidas, dejarlo en la camara o eliminarlo
def R7_rule(m, c, v, t):
    entra = 0
    if t > 1 and (v + 1) in m.V:
        entra = entra + m.IC[c, v + 1, t - 1]
    if v == value(m.vc[c]):
        entra = entra + m.QC[c, t]
        if t == 1:
            entra = entra + m.ic0[c]
    return m.IC[c, v, t] + sum(m.QCB[c, v, b, t] for b in m.B) + m.W[c, v, t] == entra
m.R7 = Constraint(m.C, m.V, m.T, rule=R7_rule)

# R25 (A3) no se puede usar un componente con menos vida util que vm
def R25_rule(m, c, v, b, t):
    if v >= value(m.vm):
        return Constraint.Skip
    return m.QCB[c, v, b, t] == 0
m.R25 = Constraint(m.C, m.V, m.B, m.T, rule=R25_rule)

# R26 (A3) lo caducado (vida 0) no se puede guardar, hay que eliminarlo
def R26_rule(m, c, t):
    return m.IC[c, 0, t] == 0
m.R26 = Constraint(m.C, m.T, rule=R26_rule)

# R27 (A3) solo se elimina lo caducado
def R27_rule(m, c, v, t):
    if v == 0:
        return Constraint.Skip
    return m.W[c, v, t] == 0
m.R27 = Constraint(m.C, m.V, m.T, rule=R27_rule)

# ---------------- ingredientes ----------------

# R8 los ingredientes no se guardan, se usa lo que se compra
def R8_rule(m, i, t):
    return m.QI[i, t] == sum(m.QIB[i, b, t] for b in m.B)
m.R8 = Constraint(m.I, m.T, rule=R8_rule)

# R9 disponibilidad de ingredientes
def R9_rule(m, i, t):
    return m.QI[i, t] <= m.di[i, t]
m.R9 = Constraint(m.I, m.T, rule=R9_rule)

# ---------------- elaboracion y recetas ----------------

# R10 la bebida pesa lo mismo que la suma de lo que lleva (A3: componentes de cualquier vida)
def R10_rule(m, b, t):
    return m.QB[b, t] == (sum(m.QCB[c, v, b, t] for c in m.C for v in m.V)
                          + sum(m.QIB[i, b, t] for i in m.I))
m.R10 = Constraint(m.B, m.T, rule=R10_rule)

# R11 limites de la receta para los componentes
def R11a_rule(m, c, b, t):
    return sum(m.QCB[c, v, b, t] for v in m.V) >= m.cmin[c, b] * m.QB[b, t]
m.R11a = Constraint(m.C, m.B, m.T, rule=R11a_rule)

def R11b_rule(m, c, b, t):
    return sum(m.QCB[c, v, b, t] for v in m.V) <= m.cmax[c, b] * m.QB[b, t]
m.R11b = Constraint(m.C, m.B, m.T, rule=R11b_rule)

# R12 limites de la receta para los ingredientes
# (Origen y Pro no llevan fruta porque su imax es 0)
def R12a_rule(m, i, b, t):
    return m.QIB[i, b, t] >= m.imin[i, b] * m.QB[b, t]
m.R12a = Constraint(m.I, m.B, m.T, rule=R12a_rule)

def R12b_rule(m, i, b, t):
    return m.QIB[i, b, t] <= m.imax[i, b] * m.QB[b, t]
m.R12b = Constraint(m.I, m.B, m.T, rule=R12b_rule)

# ---------------- linea de elaboracion de bebidas ----------------

# R17 (A2) horas de la linea: preparaciones + elaboracion <= horas normales + turno extra
def R17_rule(m, t):
    return (sum(m.tsu[b] * m.YB[b, t] + m.tp[b] * m.QB[b, t] for b in m.B)
            <= m.capprod + m.he * m.YT[t])
m.R17 = Constraint(m.T, rule=R17_rule)

# R24 (A2) como mucho ntm turnos extra en la semana (y uno al dia porque YT es binaria)
def R24_rule(m):
    return sum(m.YT[t] for t in m.T) <= m.ntm
m.R24 = Constraint(rule=R24_rule)

# R18 si se fabrica una bebida, al menos el lote minimo
def R18_rule(m, b, t):
    return m.QB[b, t] >= m.lm[b] * m.YB[b, t]
m.R18 = Constraint(m.B, m.T, rule=R18_rule)

# R19 si no se prepara la linea para b no se puede fabricar b
# (A2) como M usamos lo maximo que cabe en un dia con turno extra: (capprod + he - tsu) / tp
def R19_rule(m, b, t):
    return m.QB[b, t] <= (m.capprod + m.he - m.tsu[b]) / m.tp[b] * m.YB[b, t]
m.R19 = Constraint(m.B, m.T, rule=R19_rule)

# R20 como mucho ncm bebidas distintas al dia
def R20_rule(m, t):
    return sum(m.YB[b, t] for b in m.B) <= m.ncm[t]
m.R20 = Constraint(m.T, rule=R20_rule)

# ---------------- inventario de bebidas y camara ----------------

# R13 inventario de bebidas
def R13_rule(m, b, t):
    if t == 1:
        return m.IB[b, t] == m.ib0[b] + m.QB[b, t] - sum(m.VB[b, mm, t] for mm in m.M)
    else:
        return m.IB[b, t] == m.IB[b, t-1] + m.QB[b, t] - sum(m.VB[b, mm, t] for mm in m.M)
m.R13 = Constraint(m.B, m.T, rule=R13_rule)

# R14 capacidad de la camara, con el stock al final de cada dia (A3: suma en v)
def R14_rule(m, t):
    return (sum(m.ec[c] * m.IC[c, v, t] for c in m.C for v in m.V)
            + sum(m.eb[b] * m.IB[b, t] for b in m.B)) <= m.capalm
m.R14 = Constraint(m.T, rule=R14_rule)

# ---------------- ventas y demanda diferida (A1) ----------------

# R15 (A1) cada dia hay que servir al menos vmin (la parte que no se puede aplazar)
# ya no hay tope vmax: se puede servir la demanda del dia y la pendiente de dias anteriores
def R15_rule(m, b, mm, t):
    return m.VB[b, mm, t] >= m.vmin[b, mm, t]
m.R15 = Constraint(m.B, m.M, m.T, rule=R15_rule)

# R21 (A1) demanda pendiente = pendiente de ayer + demanda de hoy - lo que se vende hoy
def R21_rule(m, b, mm, t):
    if t == 1:
        return m.DD[b, mm, t] == m.vmax[b, mm, t] - m.VB[b, mm, t]
    else:
        return m.DD[b, mm, t] == m.DD[b, mm, t-1] + m.vmax[b, mm, t] - m.VB[b, mm, t]
m.R21 = Constraint(m.B, m.M, m.T, rule=R21_rule)

# R22 (A1) lo pendiente no puede superar el porcentaje diferible de la demanda del dia
def R22_rule(m, b, mm, t):
    return m.DD[b, mm, t] <= m.pdif[b] * m.vmax[b, mm, t]
m.R22 = Constraint(m.B, m.M, m.T, rule=R22_rule)

# R23 (A1) el viernes tiene que estar servida toda la demanda de la semana
def R23_rule(m, b, mm):
    return m.DD[b, mm, m.T.last()] == 0
m.R23 = Constraint(m.B, m.M, rule=R23_rule)

# la no negatividad, la integralidad y las binarias van en la definicion de las variables

# =============================================================================
# LECTURA DE DATOS
# =============================================================================
try:
    ruta = os.path.dirname(os.path.abspath(__file__))
except NameError:
    ruta = os.getcwd()
if not os.path.isfile(os.path.join(ruta, 'data', 'Index_t.tab')):
    ruta = os.getcwd()
DATOS = os.path.join(ruta, 'data')


def cargar_datos(cambios=None):
    # cambios: diccionario {nombre del parametro: fichero .tab alternativo}
    # sirve para los escenarios de la experimentacion; si esta vacio es el caso base
    if cambios is None:
        cambios = {}

    def f(param, nombre):
        return os.path.join(DATOS, cambios.get(param, nombre))

    dp = DataPortal()

    dp.load(filename=f('T', 'Index_t.tab'), set=m.T)
    dp.load(filename=f('C', 'Index_c.tab'), set=m.C)
    dp.load(filename=f('I', 'Index_i.tab'), set=m.I)
    dp.load(filename=f('B', 'Index_b.tab'), set=m.B)
    dp.load(filename=f('M', 'Index_m.tab'), set=m.M)
    dp.load(filename=f('V', 'Index_v.tab'), set=m.V)
    dp.load(filename=f('K', 'Index_k.tab'), set=m.K)

    dp.load(filename=f('capl', 'Param_capl.tab'), param=m.capl)
    dp.load(filename=f('vlmax', 'Param_vlmax.tab'), param=m.vlmax)
    dp.load(filename=f('capalm', 'Param_capalm.tab'), param=m.capalm)
    dp.load(filename=f('capprod', 'Param_capprod.tab'), param=m.capprod)
    dp.load(filename=f('pl', 'Param_pl.tab'), param=m.pl)
    dp.load(filename=f('cl', 'Param_cl.tab'), param=m.cl)
    dp.load(filename=f('cpl', 'Param_cpl.tab'), param=m.cpl)
    dp.load(filename=f('cdl', 'Param_cdl.tab'), param=m.cdl)
    dp.load(filename=f('cac', 'Param_cac.tab'), param=m.cac)
    dp.load(filename=f('cab', 'Param_cab.tab'), param=m.cab)
    dp.load(filename=f('he', 'Param_he.tab'), param=m.he)
    dp.load(filename=f('ntm', 'Param_ntm.tab'), param=m.ntm)
    dp.load(filename=f('che', 'Param_che.tab'), param=m.che)
    dp.load(filename=f('vm', 'Param_vm.tab'), param=m.vm)
    dp.load(filename=f('hm', 'Param_hm.tab'), param=m.hm)
    dp.load(filename=f('cm', 'Param_cm.tab'), param=m.cm)
    dp.load(filename=f('MQCK', 'Param_MQCK.tab'), param=m.MQCK)

    # el conjunto S se lee de Param_capcam.tab, porque Index_s.tab trae los dias (1-5)
    # en lugar de los dos tipos de camion
    dp.load(filename=f('capcam', 'Param_capcam.tab'), param=m.capcam, index=m.S)
    dp.load(filename=f('cc', 'Param_cc.tab'), param=m.cc)

    dp.load(filename=f('hl', 'Param_hl.tab'), param=m.hl, index=(m.T))
    dp.load(filename=f('ht', 'Param_ht.tab'), param=m.ht, index=(m.T))
    dp.load(filename=f('ncm', 'Param_ncm.tab'), param=m.ncm, index=(m.T))
    dp.load(filename=f('r', 'Param_r.tab'), param=m.r, index=(m.C))
    dp.load(filename=f('ct', 'Param_ct.tab'), param=m.ct, index=(m.C))
    dp.load(filename=f('ic0', 'Param_ic0.tab'), param=m.ic0, index=(m.C))
    dp.load(filename=f('ec', 'Param_ec.tab'), param=m.ec, index=(m.C))
    dp.load(filename=f('vc', 'Param_vc.tab'), param=m.vc, index=(m.C))
    dp.load(filename=f('cdes', 'Param_cdes.tab'), param=m.cdes, index=(m.C))
    dp.load(filename=f('ci', 'Param_ci.tab'), param=m.ci, index=(m.I))
    dp.load(filename=f('ib0', 'Param_ib0.tab'), param=m.ib0, index=(m.B))
    dp.load(filename=f('eb', 'Param_eb.tab'), param=m.eb, index=(m.B))
    dp.load(filename=f('lm', 'Param_lm.tab'), param=m.lm, index=(m.B))
    dp.load(filename=f('tsu', 'Param_tsu.tab'), param=m.tsu, index=(m.B))
    dp.load(filename=f('tp', 'Param_tp.tab'), param=m.tp, index=(m.B))
    dp.load(filename=f('csu', 'Param_csu.tab'), param=m.csu, index=(m.B))
    dp.load(filename=f('pdif', 'Param_pdif.tab'), param=m.pdif, index=(m.B))
    dp.load(filename=f('cdif', 'Param_cdif.tab'), param=m.cdif, index=(m.B))

    # (A4) se sustituye Param_tt.tab por Param_tt-Amp4.tab (tiempos segun mantenimientos)
    dp.load(filename=f('tt', 'Param_tt-Amp4.tab'), param=m.tt, index=(m.C, m.K))
    dp.load(filename=f('di', 'Param_di.tab'), param=m.di, index=(m.I, m.T))
    dp.load(filename=f('cmin', 'Param_cmin.tab'), param=m.cmin, index=(m.C, m.B))
    dp.load(filename=f('cmax', 'Param_cmax.tab'), param=m.cmax, index=(m.C, m.B))
    dp.load(filename=f('imin', 'Param_imin.tab'), param=m.imin, index=(m.I, m.B))
    dp.load(filename=f('imax', 'Param_imax.tab'), param=m.imax, index=(m.I, m.B))
    dp.load(filename=f('pv', 'Param_pv.tab'), param=m.pv, index=(m.B, m.M))

    dp.load(filename=f('vmin', 'Param_vmin.tab'), param=m.vmin, index=(m.B, m.M, m.T))
    dp.load(filename=f('vmax', 'Param_vmax.tab'), param=m.vmax, index=(m.B, m.M, m.T))
    return dp


# =============================================================================
# RESOLUCION
# =============================================================================
def resolver(cambios=None, tee=False):
    # devuelve la instancia, los resultados del solver y si se ha encontrado el optimo
    inst = m.create_instance(cargar_datos(cambios))
    opt = SolverFactory(SOLVER)
    if SOLVER == 'gurobi':
        opt.options['TimeLimit'] = 3600
        opt.options['MIPGap'] = 1e-6
    results = opt.solve(inst, tee=tee, load_solutions=False)
    tc = results.solver.termination_condition
    optimo = (tc == TerminationCondition.optimal)
    if optimo:
        inst.solutions.load_from(results)
    return inst, results, optimo


# =============================================================================
# RESULTADOS
# lo sacamos en tablas por pantalla para poder copiarlo al informe
# =============================================================================
dias = {1: 'Lunes', 2: 'Martes', 3: 'Miercoles', 4: 'Jueves', 5: 'Viernes'}
comps = {1: 'Base magra', 2: 'Grasa'}
ingres = {1: 'Concentrado', 2: 'Fruta', 3: 'Aroma', 4: 'Agua'}
bebidas = {1: 'Origen', 2: 'Pro', 3: 'Fruta'}
canales = {1: 'Comprometido', 2: 'Oportunidad'}


def linea():
    print('-' * 78)


def titulo(txt):
    print()
    linea()
    print(txt)
    linea()


def partidas(inst):
    # desglose del beneficio de la semana (eur); los costes en negativo
    T = list(inst.T)
    p = {}
    p['Ingresos venta bebidas'] = sum(value(inst.pv[b, mm] * inst.VB[b, mm, t])
                                      for b in inst.B for mm in inst.M for t in T)
    p['Ingresos venta leche al gestor'] = sum(value(inst.pl * inst.VL[t]) for t in T)
    p['Compra de leche'] = -sum(value(inst.cl * inst.QA[t]) for t in T)
    p['Camiones'] = -sum(value(inst.cc[s] * inst.NC[s, t]) for s in inst.S for t in T)
    p['Coste procesado leche'] = -sum(value(inst.cpl * inst.QL[t]) for t in T)
    p['Coste leche excedente'] = -sum(value(inst.cdl * inst.DL[t]) for t in T)
    p['Coste tratamiento termico'] = -sum(value(inst.ct[c] * inst.QC[c, t]) for c in inst.C for t in T)
    p['Coste ingredientes'] = -sum(value(inst.ci[i] * inst.QI[i, t]) for i in inst.I for t in T)
    p['Coste preparaciones linea'] = -sum(value(inst.csu[b] * inst.YB[b, t]) for b in inst.B for t in T)
    p['Coste almacenamiento'] = -sum(value(inst.CosteAlmacen[t]) for t in T)
    p['Penalizacion demanda diferida'] = -sum(value(inst.CosteDiferida[t]) for t in T)
    p['Turnos extraordinarios'] = -sum(value(inst.CosteTurno[t]) for t in T)
    p['Eliminacion caducados'] = -sum(value(inst.CosteCaducado[t]) for t in T)
    p['Mantenimientos'] = -sum(value(inst.CosteMant[t]) for t in T)
    return p


def programa_mant(inst):
    return [k for k in inst.K if value(inst.YF[k]) > 0.5][0]


def val(x):
    # valor de la variable/expresion sin los -0.0 que a veces deja el solver
    y = value(x)
    return 0.0 if abs(y) < 1e-6 else y


def mostrar_resultados(inst):
    T = list(inst.T)

    titulo('RESUMEN ECONOMICO (EUR)')
    for k, x in partidas(inst).items():
        print('%-32s %12.2f' % (k, 0.0 if abs(x) < 1e-6 else x))
    linea()
    print('%-32s %12.2f' % ('BENEFICIO TOTAL', val(inst.obj)))

    titulo('APROVISIONAMIENTO Y DESTINO DE LA LECHE (kg)')
    print('%-10s %6s %6s %10s %10s %9s %9s %9s'
          % ('Dia', 'C.peq', 'C.med', 'Comprada', 'Procesada', 'Gestor', 'Excedente', 'Perdidas'))
    for t in T:
        print('%-10s %6.0f %6.0f %10.1f %10.1f %9.1f %9.1f %9.1f'
              % (dias[t], val(inst.NC[1, t]), val(inst.NC[2, t]), val(inst.QA[t]),
                 val(inst.QL[t]), val(inst.VL[t]), val(inst.DL[t]), val(inst.QD[t])))

    k = programa_mant(inst)
    titulo('MANTENIMIENTO Y TURNOS EXTRA')
    print('Programa elegido: %d mantenimientos en la semana' % k)
    print('Tiempos de tratamiento aplicados (h/kg): base %.5f, grasa %.5f'
          % (val(inst.tt[1, k]), val(inst.tt[2, k])))
    print('%-10s %14s %14s' % ('Dia', 'Mantenimiento', 'Turno extra'))
    for t in T:
        print('%-10s %14s %14s' % (dias[t], 'si' if val(inst.YM[t]) > 0.5 else '-',
                                   'si' if val(inst.YT[t]) > 0.5 else '-'))

    titulo('USO DE RECURSOS')
    print('%-10s %15s %17s %15s %18s' % ('Dia', 'Recepcion (h)', 'Tratamiento (h)', 'Elaboracion (h)', 'Camara (ud)'))
    for t in T:
        h_lin = val(inst.QL[t]) / val(inst.capl)
        h_tra = sum(val(inst.tt[c, kk] * inst.QCK[c, t, kk]) for c in inst.C for kk in inst.K)
        h_tra_disp = val(inst.ht[t]) - val(inst.hm) * val(inst.YM[t])
        h_ela = sum(val(inst.tsu[b] * inst.YB[b, t] + inst.tp[b] * inst.QB[b, t]) for b in inst.B)
        h_ela_disp = val(inst.capprod) + val(inst.he) * val(inst.YT[t])
        ocup = (sum(val(inst.ec[c] * inst.IC[c, v, t]) for c in inst.C for v in inst.V)
                + sum(val(inst.eb[b] * inst.IB[b, t]) for b in inst.B))
        print('%-10s %6.2f / %-6.0f %7.2f / %-6.0f %6.2f / %-6.0f %8.1f / %-6.0f'
              % (dias[t], h_lin, val(inst.hl[t]), h_tra, h_tra_disp,
                 h_ela, h_ela_disp, ocup, val(inst.capalm)))

    titulo('PLAN DE LA LINEA DE ELABORACION')
    for t in T:
        hechas = [bebidas[b] for b in inst.B if val(inst.YB[b, t]) > 0.5]
        print('%-10s %s' % (dias[t], ', '.join(hechas) if hechas else '-'))

    titulo('COMPONENTES POR VIDA UTIL (kg)')
    print('%-10s %-11s %9s %9s %9s %9s %9s %9s'
          % ('Dia', 'Componente', 'Obtenido', 'Uso v=2', 'Uso v=1', 'Stock v=2', 'Stock v=1', 'Eliminado'))
    for t in T:
        for c in inst.C:
            uso = {v: sum(val(inst.QCB[c, v, b, t]) for b in inst.B) for v in inst.V}
            print('%-10s %-11s %9.1f %9.1f %9.1f %9.1f %9.1f %9.1f'
                  % (dias[t], comps[c], val(inst.QC[c, t]), uso[2], uso[1],
                     val(inst.IC[c, 2, t]), val(inst.IC[c, 1, t]),
                     sum(val(inst.W[c, v, t]) for v in inst.V)))

    titulo('INGREDIENTES COMPRADOS (kg)')
    print('%-10s' % 'Dia' + ''.join('%14s' % ingres[i] for i in inst.I))
    for t in T:
        print('%-10s' % dias[t] + ''.join('%14.1f' % val(inst.QI[i, t]) for i in inst.I))

    titulo('BEBIDAS (kg)')
    print('%-10s %-7s %10s %12s %12s %10s' % ('Dia', 'Bebida', 'Fabricada', 'Comprometido', 'Oportunidad', 'Stock fin'))
    for t in T:
        for b in inst.B:
            print('%-10s %-7s %10.1f %12.1f %12.1f %10.1f'
                  % (dias[t], bebidas[b], val(inst.QB[b, t]),
                     val(inst.VB[b, 1, t]), val(inst.VB[b, 2, t]), val(inst.IB[b, t])))

    titulo('DEMANDA PENDIENTE AL FINAL DEL DIA (kg)')
    print('%-10s %-7s %12s %12s' % ('Dia', 'Bebida', 'Comprometido', 'Oportunidad'))
    for t in T:
        for b in inst.B:
            print('%-10s %-7s %12.1f %12.1f'
                  % (dias[t], bebidas[b], val(inst.DD[b, 1, t]), val(inst.DD[b, 2, t])))

    titulo('COMPOSICION MEDIA DE LAS BEBIDAS (% en peso, toda la semana)')
    print('%-12s' % '' + ''.join('%10s' % bebidas[b] for b in inst.B))
    tot = {b: sum(val(inst.QB[b, t]) for t in T) for b in inst.B}
    for c in inst.C:
        print('%-12s' % comps[c] + ''.join(
            '%10.2f' % (100 * sum(val(inst.QCB[c, v, b, t]) for v in inst.V for t in T) / tot[b])
            for b in inst.B))
    for i in inst.I:
        print('%-12s' % ingres[i] + ''.join(
            '%10.2f' % (100 * sum(val(inst.QIB[i, b, t]) for t in T) / tot[b]) for b in inst.B))


# =============================================================================
# VALIDACION
# se comprueba la solucion con calculos hechos aparte, a partir de los datos,
# sin usar las restricciones del modelo
# =============================================================================
def validar(inst, tol=1e-4):
    T = list(inst.T)
    V = list(inst.V)
    k = programa_mant(inst)
    filas = []   # (bloque, comprobacion, numero de casos, peor desviacion)

    def comprueba(bloque, texto, desv):
        # desv: lista de desviaciones (>0 significa que se incumple)
        peor = max([0.0] + list(desv))
        filas.append((bloque, texto, len(desv), peor))

    x = lambda v: value(v)

    # leche
    comprueba('Leche', 'Comprada = capacidad de los camiones',
              [abs(x(inst.QA[t]) - sum(x(inst.capcam[s]) * x(inst.NC[s, t]) for s in inst.S)) for t in T])
    comprueba('Leche', 'Comprada = procesada + gestor + excedente',
              [abs(x(inst.QA[t]) - x(inst.QL[t]) - x(inst.VL[t]) - x(inst.DL[t])) for t in T])
    comprueba('Leche', 'Procesada <= capl * hl',
              [x(inst.QL[t]) - x(inst.capl) * x(inst.hl[t]) for t in T])
    comprueba('Leche', 'Gestor <= vlmax', [x(inst.VL[t]) - x(inst.vlmax) for t in T])
    comprueba('Leche', 'Componentes = r * procesada; perdidas = resto',
              [abs(x(inst.QC[c, t]) - x(inst.r[c]) * x(inst.QL[t])) for c in inst.C for t in T]
              + [abs(x(inst.QD[t]) - x(inst.QL[t]) * (1 - sum(x(inst.r[c]) for c in inst.C))) for t in T])

    # tratamiento y mantenimiento (A4)
    comprueba('A4 Mantenimiento', 'Dias con mantenimiento = programa elegido',
              [abs(sum(x(inst.YM[t]) for t in T) - k)])
    comprueba('A4 Mantenimiento', 'Horas tratamiento (tiempos del programa) <= ht - hm',
              [sum(x(inst.tt[c, k]) * x(inst.QC[c, t]) for c in inst.C) - (x(inst.ht[t]) - x(inst.hm) * x(inst.YM[t])) for t in T])
    comprueba('A4 Mantenimiento', 'Nada tratado con tiempos de otro programa',
              [x(inst.QCK[c, t, kk]) for c in inst.C for t in T for kk in inst.K if kk != k])

    # vida util (A3): simulamos los lotes de componente por dia de tratamiento
    desv_lote, desv_uso, desv_elim, desv_stock = [], [], [], []
    for c in inst.C:
        vc = int(x(inst.vc[c]))
        lote = {}   # dia de tratamiento -> kg que quedan
        for t in T:
            lote[t] = x(inst.QC[c, t]) + (x(inst.ic0[c]) if t == 1 else 0)
            for v in V:
                d = t - (vc - v)          # dia en que se trato lo que hoy tiene vida v
                usado = sum(x(inst.QCB[c, v, b, t]) for b in inst.B)
                elim = x(inst.W[c, v, t])
                if d not in lote:
                    desv_lote.append(usado + elim)       # no existe ese lote: no se puede usar
                    continue
                if v < x(inst.vm):
                    desv_uso.append(usado)               # caducado: no se puede usar
                lote[d] -= usado + elim
                desv_lote.append(-lote[d])               # no se usa mas de lo que hay
                if v == 0:
                    desv_elim.append(abs(lote[d]))       # lo caducado se elimina entero
                    lote[d] = 0.0
                elif elim > 0:
                    desv_elim.append(elim)               # no se elimina lo que no ha caducado
            # el stock por vida util del modelo coincide con los lotes simulados
            for v in V:
                d = t - (vc - v)
                desv_stock.append(abs(x(inst.IC[c, v, t]) - (lote[d] if d in lote and v > 0 else 0.0)))
    comprueba('A3 Vida util', 'Ningun lote se usa por encima de lo tratado', desv_lote)
    comprueba('A3 Vida util', 'No se usa componente con vida < vm', desv_uso)
    comprueba('A3 Vida util', 'Se elimina todo lo caducado y solo eso', desv_elim)
    comprueba('A3 Vida util', 'Stock del modelo = stock simulado por lotes', desv_stock)

    # ingredientes y recetas
    comprueba('Ingredientes', 'Comprado = usado y <= disponibilidad',
              [abs(x(inst.QI[i, t]) - sum(x(inst.QIB[i, b, t]) for b in inst.B)) for i in inst.I for t in T]
              + [x(inst.QI[i, t]) - x(inst.di[i, t]) for i in inst.I for t in T])
    desv_masa, desv_rec = [], []
    for b in inst.B:
        for t in T:
            qb = x(inst.QB[b, t])
            comp = {c: sum(x(inst.QCB[c, v, b, t]) for v in V) for c in inst.C}
            ing = {i: x(inst.QIB[i, b, t]) for i in inst.I}
            desv_masa.append(abs(qb - sum(comp.values()) - sum(ing.values())))
            if qb > tol:
                for c in inst.C:
                    p = comp[c] / qb
                    desv_rec += [x(inst.cmin[c, b]) - p, p - x(inst.cmax[c, b])]
                for i in inst.I:
                    p = ing[i] / qb
                    desv_rec += [x(inst.imin[i, b]) - p, p - x(inst.imax[i, b])]
    comprueba('Recetas', 'Bebida = suma de lo que lleva', desv_masa)
    comprueba('Recetas', 'Proporciones dentro de los intervalos', desv_rec)

    # linea de elaboracion (y A2)
    comprueba('Linea', 'Lote minimo si se fabrica; nada si no',
              [x(inst.lm[b]) * x(inst.YB[b, t]) - x(inst.QB[b, t]) for b in inst.B for t in T]
              + [x(inst.QB[b, t]) * (1 - x(inst.YB[b, t])) for b in inst.B for t in T])
    comprueba('Linea', 'Bebidas distintas <= ncm',
              [sum(x(inst.YB[b, t]) for b in inst.B) - x(inst.ncm[t]) for t in T])
    comprueba('A2 Turno extra', 'Horas linea <= capprod + he * turno',
              [sum(x(inst.tsu[b]) * x(inst.YB[b, t]) + x(inst.tp[b]) * x(inst.QB[b, t]) for b in inst.B) - (x(inst.capprod) + x(inst.he) * x(inst.YT[t])) for t in T])
    comprueba('A2 Turno extra', 'Turnos en la semana <= ntm',
              [sum(x(inst.YT[t]) for t in T) - x(inst.ntm)])

    # inventario de bebidas y camara
    desv_ib = []
    for b in inst.B:
        stock = x(inst.ib0[b])
        for t in T:
            stock += x(inst.QB[b, t]) - sum(x(inst.VB[b, mm, t]) for mm in inst.M)
            desv_ib += [abs(stock - x(inst.IB[b, t])), -stock]
    comprueba('Inventario', 'Stock de bebidas simulado = IB y >= 0', desv_ib)
    comprueba('Inventario', 'Ocupacion de la camara <= capalm',
              [sum(x(inst.ec[c]) * x(inst.IC[c, v, t]) for c in inst.C for v in V) + sum(x(inst.eb[b]) * x(inst.IB[b, t]) for b in inst.B) - x(inst.capalm) for t in T])

    # ventas y demanda diferida (A1)
    desv_pend, desv_lim = [], []
    for b in inst.B:
        for mm in inst.M:
            pend = 0.0
            for t in T:
                pend += x(inst.vmax[b, mm, t]) - x(inst.VB[b, mm, t])
                desv_pend += [abs(pend - x(inst.DD[b, mm, t])), -pend]
                desv_lim.append(pend - x(inst.pdif[b]) * x(inst.vmax[b, mm, t]))
    comprueba('A1 Demanda', 'Ventas >= vmin cada dia',
              [x(inst.vmin[b, mm, t]) - x(inst.VB[b, mm, t]) for b in inst.B for mm in inst.M for t in T])
    comprueba('A1 Demanda', 'Pendiente = demanda acumulada - ventas acumuladas >= 0', desv_pend)
    comprueba('A1 Demanda', 'Pendiente <= pdif * demanda del dia', desv_lim)
    comprueba('A1 Demanda', 'Toda la demanda servida el viernes',
              [abs(sum(x(inst.VB[b, mm, t]) for t in T) - sum(x(inst.vmax[b, mm, t]) for t in T)) for b in inst.B for mm in inst.M])

    # dominios
    todas = [v for comp in (inst.QA, inst.QL, inst.VL, inst.DL, inst.QD, inst.QC, inst.IC, inst.QCB, inst.W,
                            inst.QI, inst.QIB, inst.QB, inst.IB, inst.VB, inst.DD, inst.QCK) for v in comp.values()]
    comprueba('Dominios', 'Variables continuas >= 0', [-x(v) for v in todas])
    comprueba('Dominios', 'NC entero >= 0',
              [abs(x(v) - round(x(v))) for v in inst.NC.values()]
              + [-x(v) for v in inst.NC.values()])
    binarias = list(inst.YB.values()) + list(inst.YT.values()) + list(inst.YM.values()) + list(inst.YF.values())
    comprueba('Dominios', 'YB, YT, YM, YF binarias',
              [min(abs(x(v)), abs(x(v) - 1)) for v in binarias])

    # beneficio recalculado a mano
    T5 = T
    ben = (sum(x(inst.pv[b, mm]) * x(inst.VB[b, mm, t]) for b in inst.B for mm in inst.M for t in T5)
           + sum(x(inst.pl) * x(inst.VL[t]) - x(inst.cl) * x(inst.QA[t]) - x(inst.cpl) * x(inst.QL[t]) - x(inst.cdl) * x(inst.DL[t]) for t in T5)
           - sum(x(inst.cc[s]) * x(inst.NC[s, t]) for s in inst.S for t in T5)
           - sum(x(inst.ct[c]) * x(inst.QC[c, t]) for c in inst.C for t in T5)
           - sum(x(inst.ci[i]) * x(inst.QI[i, t]) for i in inst.I for t in T5)
           - sum(x(inst.csu[b]) * x(inst.YB[b, t]) for b in inst.B for t in T5)
           - sum(x(inst.cac) * x(inst.IC[c, v, t]) for c in inst.C for v in V for t in T5)
           - sum(x(inst.cab) * x(inst.IB[b, t]) for b in inst.B for t in T5)
           - sum(x(inst.cdif[b]) * x(inst.DD[b, mm, t]) for b in inst.B for mm in inst.M for t in T5)
           - sum(x(inst.che) * x(inst.YT[t]) + x(inst.cm) * x(inst.YM[t]) for t in T5)
           - sum(x(inst.cdes[c]) * x(inst.W[c, v, t]) for c in inst.C for v in V for t in T5))
    comprueba('Beneficio', 'Beneficio recalculado = valor objetivo', [abs(ben - value(inst.obj))])

    titulo('VALIDACION DE LA SOLUCION (desviacion > %g = incumplimiento)' % tol)
    print('%-17s %-52s %5s %10s %4s' % ('Bloque', 'Comprobacion', 'Casos', 'Peor desv.', ''))
    todo_ok = True
    for bloque, texto, n, peor in filas:
        ok = peor <= tol
        todo_ok = todo_ok and ok
        print('%-17s %-52s %5d %10.2e %4s' % (bloque, texto, n, peor, 'OK' if ok else 'MAL'))
    print('Beneficio recalculado: %.2f eur' % ben)
    print('RESULTADO: %s' % ('la solucion cumple todas las comprobaciones' if todo_ok else 'HAY INCUMPLIMIENTOS'))
    return filas, todo_ok


# =============================================================================
# EXPERIMENTACION
# cada escenario es un diccionario {parametro: fichero .tab alternativo};
# los parametros que no aparecen se leen de los ficheros del caso base
# =============================================================================
EXPERIMENTOS = {
    # E1: que pasaria si la demanda semanal (vmax y vmin) variara respecto a la prevista
    'Exp1': [
        ('D090', {'vmax': 'Exp1/Param_vmax_D090.tab', 'vmin': 'Exp1/Param_vmin_D090.tab'}),
        ('D100 (ref.)', {}),
        ('D110', {'vmax': 'Exp1/Param_vmax_D110.tab', 'vmin': 'Exp1/Param_vmin_D110.tab'}),
        ('D120', {'vmax': 'Exp1/Param_vmax_D120.tab', 'vmin': 'Exp1/Param_vmin_D120.tab'}),
        ('D130', {'vmax': 'Exp1/Param_vmax_D130.tab', 'vmin': 'Exp1/Param_vmin_D130.tab'}),
        ('D132', {'vmax': 'Exp1/Param_vmax_D132.tab', 'vmin': 'Exp1/Param_vmin_D132.tab'}),
        ('D133', {'vmax': 'Exp1/Param_vmax_D133.tab', 'vmin': 'Exp1/Param_vmin_D133.tab'}),
        # diagnostico de la infactibilidad: D133 relajando un recurso cada vez
        ('D133+turnos', {'vmax': 'Exp1/Param_vmax_D133.tab', 'vmin': 'Exp1/Param_vmin_D133.tab',
                         'ntm': 'Exp1/Param_ntm_5.tab'}),
        ('D133+tratam.', {'vmax': 'Exp1/Param_vmax_D133.tab', 'vmin': 'Exp1/Param_vmin_D133.tab',
                          'ht': 'Exp1/Param_ht_x150.tab'}),
        ('D133+camara', {'vmax': 'Exp1/Param_vmax_D133.tab', 'vmin': 'Exp1/Param_vmin_D133.tab',
                         'capalm': 'Exp1/Param_capalm_11000.tab'}),
        ('D133+ncm3', {'vmax': 'Exp1/Param_vmax_D133.tab', 'vmin': 'Exp1/Param_vmin_D133.tab',
                       'ncm': 'Exp1/Param_ncm_3.tab'}),
    ],
    # E2: que pasaria si se redujera la flexibilidad de los nuevos acuerdos
    # (porcentaje diferible pdif y numero maximo de turnos extra ntm)
    'Exp2': [
        ('P000-N0', {'pdif': 'Exp2/Param_pdif_P000.tab', 'ntm': 'Exp2/Param_ntm_0.tab'}),
        ('P000-N1', {'pdif': 'Exp2/Param_pdif_P000.tab', 'ntm': 'Exp2/Param_ntm_1.tab'}),
        ('P000-N2', {'pdif': 'Exp2/Param_pdif_P000.tab'}),
        ('P050-N0', {'pdif': 'Exp2/Param_pdif_P050.tab', 'ntm': 'Exp2/Param_ntm_0.tab'}),
        ('P050-N1', {'pdif': 'Exp2/Param_pdif_P050.tab', 'ntm': 'Exp2/Param_ntm_1.tab'}),
        ('P050-N2', {'pdif': 'Exp2/Param_pdif_P050.tab'}),
        ('P100-N0', {'ntm': 'Exp2/Param_ntm_0.tab'}),
        ('P100-N1', {'ntm': 'Exp2/Param_ntm_1.tab'}),
        ('P100-N2 (ref.)', {}),
    ],
}


def indicadores(inst):
    # indicadores para comparar escenarios (se calculan sobre la solucion optima)
    T = list(inst.T)
    p = partidas(inst)
    demanda = sum(value(inst.vmax[b, mm, t]) for b in inst.B for mm in inst.M for t in T)
    h_usadas = sum(value(inst.tsu[b] * inst.YB[b, t] + inst.tp[b] * inst.QB[b, t]) for b in inst.B for t in T)
    h_disp = sum(value(inst.capprod) + value(inst.he) * value(inst.YT[t]) for t in T)
    ocup = [(sum(value(inst.ec[c] * inst.IC[c, v, t]) for c in inst.C for v in inst.V)
             + sum(value(inst.eb[b] * inst.IB[b, t]) for b in inst.B)) for t in T]
    return {
        'Beneficio (eur)': value(inst.obj),
        'Ingresos (eur)': p['Ingresos venta bebidas'] + p['Ingresos venta leche al gestor'],
        'Demanda (kg)': demanda,
        'Beneficio/kg (eur/kg)': value(inst.obj) / demanda,
        'Leche comprada (kg)': sum(value(inst.QA[t]) for t in T),
        'Camiones': sum(value(inst.NC[s, t]) for s in inst.S for t in T),
        'Preparaciones': sum(value(inst.YB[b, t]) for b in inst.B for t in T),
        'Turnos extra': sum(value(inst.YT[t]) for t in T),
        'Mantenimientos': programa_mant(inst),
        'Diferida (kg.dia)': sum(value(inst.DD[b, mm, t]) for b in inst.B for mm in inst.M for t in T),
        'Penalizacion (eur)': -p['Penalizacion demanda diferida'],
        'Caducado (kg)': sum(value(inst.W[c, v, t]) for c in inst.C for v in inst.V for t in T),
        'Uso linea (%)': 100 * h_usadas / h_disp,
        'Camara max (%)': 100 * max(ocup) / value(inst.capalm),
    }


def experimento(nombre):
    filas = []
    for esc, cambios in EXPERIMENTOS[nombre]:
        inst, results, optimo = resolver(cambios)
        fila = {'Escenario': esc, 'Estado': str(results.solver.termination_condition)}
        if optimo:
            fila.update(indicadores(inst))
        filas.append(fila)

    titulo('%s - RESULTADOS POR ESCENARIO' % nombre)
    claves = ['Beneficio (eur)', 'Beneficio/kg (eur/kg)', 'Leche comprada (kg)', 'Preparaciones', 'Turnos extra',
              'Mantenimientos', 'Diferida (kg.dia)', 'Penalizacion (eur)', 'Caducado (kg)', 'Uso linea (%)',
              'Camara max (%)']
    print('%-15s %-11s' % ('Escenario', 'Estado') + ''.join('%11s' % k.split(' (')[0][:10] for k in claves))
    for f in filas:
        txt = '%-15s %-11s' % (f['Escenario'], f['Estado'][:11])
        if 'Beneficio (eur)' in f:
            txt += ''.join('%11.2f' % f[k] for k in claves)
        else:
            txt += '   sin solucion (el problema no tiene ninguna solucion factible)'
        print(txt)

    # se guardan en un csv para hacer las tablas de la memoria
    with open(os.path.join(ruta, 'resultados_%s.csv' % nombre), 'w') as fh:
        cab = ['Escenario', 'Estado'] + list(indicadores_vacios())
        fh.write(';'.join(cab) + '\n')
        for f in filas:
            fh.write(';'.join(str(round(f[k], 4) + 0.0) if isinstance(f.get(k), float) else str(f.get(k, '')) for k in cab) + '\n')
    return filas


def indicadores_vacios():
    return ['Beneficio (eur)', 'Ingresos (eur)', 'Demanda (kg)', 'Beneficio/kg (eur/kg)', 'Leche comprada (kg)',
            'Camiones', 'Preparaciones', 'Turnos extra', 'Mantenimientos', 'Diferida (kg.dia)',
            'Penalizacion (eur)', 'Caducado (kg)', 'Uso linea (%)', 'Camara max (%)']


# =============================================================================
# VISUALIZACION
# figuras en PNG en la carpeta 'figuras'
# =============================================================================
COL_BEB = {1: '#2a78d6', 2: '#eb6834', 3: '#1baf7a'}   # Origen, Pro, Fruta
COL_COMP = '#eda100'                                   # componentes en la camara
GRIS = '#52514e'


def _estilo(ax):
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#b5b4ae')
    ax.spines['bottom'].set_color('#b5b4ae')
    ax.tick_params(colors=GRIS)
    ax.yaxis.grid(True, color='#e6e5e0', linewidth=0.8)
    ax.set_axisbelow(True)


def graficos_base(inst, carpeta='figuras'):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    os.makedirs(os.path.join(ruta, carpeta), exist_ok=True)
    T = list(inst.T)
    nd = [dias[t][:3] for t in T]
    xs = range(len(T))

    # 1) produccion por bebida y horas de la linea
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    abajo = [0.0] * len(T)
    for b in inst.B:
        q = [value(inst.QB[b, t]) for t in T]
        a1.bar(xs, q, bottom=abajo, color=COL_BEB[b], label=bebidas[b], width=0.6, edgecolor='white', linewidth=1.5)
        abajo = [abajo[i] + q[i] for i in range(len(T))]
    a1.set_xticks(list(xs)); a1.set_xticklabels(nd); a1.set_ylabel('kg elaborados')
    a1.set_title('Produccion diaria por bebida', loc='left'); a1.legend(frameon=False); _estilo(a1)
    prep = [sum(value(inst.tsu[b] * inst.YB[b, t]) for b in inst.B) for t in T]
    elab = [sum(value(inst.tp[b] * inst.QB[b, t]) for b in inst.B) for t in T]
    disp = [value(inst.capprod) + value(inst.he) * value(inst.YT[t]) for t in T]
    a2.bar(xs, prep, color='#86b6ef', width=0.6, label='Preparacion', edgecolor='white', linewidth=1.5)
    a2.bar(xs, elab, bottom=prep, color='#1c5cab', width=0.6, label='Elaboracion', edgecolor='white', linewidth=1.5)
    a2.step([x - 0.4 for x in xs] + [len(T) - 0.6], disp + [disp[-1]], where='post', color=GRIS,
            linestyle='--', linewidth=1.5, label='Horas disponibles')
    a2.set_xticks(list(xs)); a2.set_xticklabels(nd); a2.set_ylabel('horas')
    a2.set_ylim(0, max(disp) + 1.5)
    a2.set_title('Uso de la linea de elaboracion', loc='left'); a2.legend(frameon=False, fontsize=8, ncol=3, loc='upper left'); _estilo(a2)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'base_linea.png'), dpi=160); plt.close(fig)

    # 2) ocupacion de la camara al final de cada dia
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    compo = [sum(value(inst.ec[c] * inst.IC[c, v, t]) for c in inst.C for v in inst.V) for t in T]
    ax.bar(xs, compo, color=COL_COMP, width=0.6, label='Componentes', edgecolor='white', linewidth=1.5)
    abajo = compo[:]
    for b in inst.B:
        q = [value(inst.eb[b] * inst.IB[b, t]) for t in T]
        ax.bar(xs, q, bottom=abajo, color=COL_BEB[b], width=0.6, label=bebidas[b], edgecolor='white', linewidth=1.5)
        abajo = [abajo[i] + q[i] for i in range(len(T))]
    ax.axhline(value(inst.capalm), color=GRIS, linestyle='--', linewidth=1.5)
    ax.text(len(T) - 0.5, value(inst.capalm), ' capacidad', va='center', color=GRIS, fontsize=8)
    ax.set_xticks(list(xs)); ax.set_xticklabels(nd); ax.set_ylabel('unidades de ocupacion')
    ax.set_title('Ocupacion de la camara al final del dia', loc='left')
    ax.legend(frameon=False, fontsize=8, ncol=4, loc='upper center', bbox_to_anchor=(0.5, -0.1)); _estilo(ax)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'base_camara.png'), dpi=160); plt.close(fig)

    # 3) demanda pendiente por bebida (suma de los dos canales)
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    w = 0.25
    for j, b in enumerate(inst.B):
        q = [sum(value(inst.DD[b, mm, t]) for mm in inst.M) for t in T]
        ax.bar([x + (j - 1) * w for x in xs], q, width=w, color=COL_BEB[b], label=bebidas[b], edgecolor='white', linewidth=1.5)
    ax.set_xticks(list(xs)); ax.set_xticklabels(nd); ax.set_ylabel('kg pendientes')
    ax.set_title('Demanda pendiente al final del dia', loc='left'); ax.legend(frameon=False); _estilo(ax)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'base_diferida.png'), dpi=160); plt.close(fig)

    # 4) desglose de costes
    p = partidas(inst)
    costes = sorted([(k, -x) for k, x in p.items() if x < -0.5], key=lambda z: z[1])
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh([k for k, _ in costes], [x for _, x in costes], color='#2a78d6', height=0.6)
    for i, (_, x) in enumerate(costes):
        ax.text(x, i, ' %.0f' % x, va='center', color=GRIS, fontsize=8)
    ax.set_xlabel('eur en la semana')
    ax.set_title('Costes de la semana (beneficio = %.0f eur)' % value(inst.obj), loc='left')
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False); ax.tick_params(colors=GRIS)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'base_costes.png'), dpi=160); plt.close(fig)

    # 5) utilizacion de los recursos (%) por dia
    util = []
    for t in T:
        util.append([
            100 * value(inst.QL[t]) / (value(inst.capl) * value(inst.hl[t])),
            100 * sum(value(inst.tt[c, kk] * inst.QCK[c, t, kk]) for c in inst.C for kk in inst.K)
            / (value(inst.ht[t]) - value(inst.hm) * value(inst.YM[t])),
            100 * sum(value(inst.tsu[b] * inst.YB[b, t] + inst.tp[b] * inst.QB[b, t]) for b in inst.B)
            / (value(inst.capprod) + value(inst.he) * value(inst.YT[t])),
            100 * (sum(value(inst.ec[c] * inst.IC[c, v, t]) for c in inst.C for v in inst.V)
                   + sum(value(inst.eb[b] * inst.IB[b, t]) for b in inst.B)) / value(inst.capalm)])
    rec = ['Recepcion', 'Tratamiento', 'Elaboracion', 'Camara']
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    datos = [[util[j][i] for j in range(len(T))] for i in range(len(rec))]
    im = ax.imshow(datos, cmap='Blues', vmin=0, vmax=100, aspect='auto')
    for i in range(len(rec)):
        for j in range(len(T)):
            ax.text(j, i, '%.0f%%' % datos[i][j], ha='center', va='center',
                    color='white' if datos[i][j] > 60 else '#0b0b0b', fontsize=8)
    ax.set_xticks(list(xs)); ax.set_xticklabels(nd); ax.set_yticks(range(len(rec))); ax.set_yticklabels(rec)
    ax.set_title('Utilizacion de los recursos (%)', loc='left')
    fig.colorbar(im, ax=ax, fraction=0.04)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'base_recursos.png'), dpi=160); plt.close(fig)


def graficos_exp1(filas, carpeta='figuras'):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    # solo los escenarios de demanda (no los de diagnostico)
    f = [x for x in filas if '+' not in x['Escenario']]
    fac = [int(x['Escenario'][1:4]) for x in f]
    ok = [x for x in f if 'Beneficio (eur)' in x]
    fok = [int(x['Escenario'][1:4]) for x in ok]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    a1.plot(fok, [x['Beneficio (eur)'] for x in ok], color='#2a78d6', marker='o', linewidth=2, markersize=7)
    for x in f:
        if 'Beneficio (eur)' not in x:
            a1.axvline(int(x['Escenario'][1:4]), color='#e34948', linestyle=':', linewidth=1.5)
            a1.text(int(x['Escenario'][1:4]), min(y['Beneficio (eur)'] for y in ok), ' infactible',
                    color='#e34948', fontsize=8, rotation=90, va='bottom')
    a1.set_xlabel('demanda (% de la prevista)'); a1.set_ylabel('eur')
    a1.set_title('Beneficio semanal', loc='left'); _estilo(a1)
    a2.plot(fok, [x['Uso linea (%)'] for x in ok], color='#2a78d6', marker='o', linewidth=2, markersize=7, label='Uso linea')
    a2.plot(fok, [x['Camara max (%)'] for x in ok], color='#eb6834', marker='s', linewidth=2, markersize=7, label='Camara (max.)')
    a2.set_xlabel('demanda (% de la prevista)'); a2.set_ylabel('%'); a2.set_ylim(0, 105)
    a2.set_title('Uso de la linea y de la camara', loc='left'); a2.legend(frameon=False); _estilo(a2)
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'exp1.png'), dpi=160); plt.close(fig)


def graficos_exp2(filas, carpeta='figuras'):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    pd_ = ['P000', 'P050', 'P100']
    nt_ = ['N0', 'N1', 'N2']
    val = {}
    for x in filas:
        p, n = x['Escenario'].split(' ')[0].split('-')
        val[(p, n)] = x.get('Beneficio (eur)')
    ok = [v for v in val.values() if v is not None]
    fig, ax = plt.subplots(figsize=(6, 3.8))
    datos = [[val[(p, n)] if val[(p, n)] is not None else float('nan') for n in nt_] for p in pd_]
    im = ax.imshow(datos, cmap='Blues', vmin=min(ok) - 2000, vmax=max(ok), aspect='auto')
    for i, p in enumerate(pd_):
        for j, n in enumerate(nt_):
            v = val[(p, n)]
            if v is None:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor='#f0efec', hatch='//', edgecolor='#b5b4ae'))
                ax.text(j, i, 'infactible', ha='center', va='center', color='#0b0b0b', fontsize=9)
            else:
                ax.text(j, i, '%.0f' % v, ha='center', va='center', color='white' if v > (min(ok) + max(ok)) / 2 else '#0b0b0b', fontsize=9)
    ax.set_xticks(range(3)); ax.set_xticklabels(['0 turnos', '1 turno', '2 turnos'])
    ax.set_yticks(range(3)); ax.set_yticklabels(['pdif 0%', 'pdif 50%', 'pdif 100%'])
    ax.set_xlabel('turnos extra permitidos (ntm)'); ax.set_ylabel('% del pdif original')
    ax.set_title('Beneficio semanal (eur)', loc='left')
    fig.tight_layout(); fig.savefig(os.path.join(ruta, carpeta, 'exp2.png'), dpi=160); plt.close(fig)


# =============================================================================
# PROGRAMA PRINCIPAL
# =============================================================================
if __name__ == '__main__':
    inst, results, optimo = resolver(tee=True)
    print(results)
    if not optimo:
        print('El caso base no tiene solucion optima: %s' % results.solver.termination_condition)
    else:
        mostrar_resultados(inst)
        validar(inst)
        if HACER_GRAFICOS:
            graficos_base(inst)

    if HACER_EXPERIMENTOS:
        f1 = experimento('Exp1')
        f2 = experimento('Exp2')
        if HACER_GRAFICOS:
            graficos_exp1(f1)
            graficos_exp2(f2)
