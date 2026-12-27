import sympy as sp
from sympy.core.function import AppliedUndef
from scipy.optimize import root
import numpy as np
import math
from sympy.core.numbers import NaN, ComplexInfinity, Infinity, NegativeInfinity
import pysd

# Class imports
from class_folder.emission_sector_class import emission_sector
from class_folder.charging_station_cost_and_profitability_sector_class import charging_station_cost_and_profitability_sector
from class_folder.investment_on_charging_station_sector_class import investment_on_charging_stations_sector
from class_folder.charging_station_availability_sector_class import charging_station_availability_sector
from class_folder.vehicle_cost_sector_class import vehicle_cost_sector
from class_folder.utility_function_sector import utility_function_sector
from class_folder.vehicle_fleet_sector_class import vehicle_fleet_sector

def lookup_g(h):
    return sp.Piecewise(
        (0.6*h + 0.1, sp.And((1 > h),(0 <= h))),
        (0.7, h >= 1),
        (0.1, True)
    )

def lookup_a2(b2):
    return sp.Piecewise(
        (1, 1 <= b2),
        (b2, sp.And((b2 > 0), (b2 < 1))),
        (0, True)
    )

def lookup_c3(e3):
    return sp.Piecewise(
        (1, 5 <= e3),
        (e3/4 -1/4, sp.And((e3 > 1),(e3 < 5))),
        (0, True)
    )

def lin_calc(pt1:tuple, pt2:tuple):
    x1,y1 = pt1
    x2,y2 = pt2
    m = (y1-y2)/(x1-x2)
    n = y1-m*x1
    return m,n

def lookup_a7(t):
    m1,n1 = lin_calc((2017,0),(2022.25,0.0570176))
    m2,n2 = lin_calc((2022.25,0.0570176),(2026.99,0.171053))
    m3,n3 = lin_calc((2026.99,0.171053),(2030.93,0.302632))
    m4,n4 = lin_calc((2030.93,0.302632),(2033.55,0.5))
    m5,n5 = lin_calc((2033.55,0.5),(2035.97,0.732456))
    m6,n6 = lin_calc((2035.97,0.732456),(2040.21,0.859649))
    m7,n7 = lin_calc((2040.21,0.859649),(2044.75,0.960526))
    m8,n8 = lin_calc((2044.75,0.960526),(2050,1))

    return sp.Piecewise(
        (0, t <= 2017),
        (t*m1 + n1, t <= 2022.25),
        (t*m2 + n2, t <= 2026.99),
        (t*m3 + n3, t <= 2030.93),
        (t*m4 + n4, t <= 2033.55),
        (t*m5 + n5, t <= 2035.97),
        (t*m6 + n6, t <= 2040.21),
        (t*m7 + n7, t <= 2044.75),
        (t*m8 + n8, t <= 2050),
        (1, True)
    )
    

def delay(final, delay, initial, t, aux=None, initial_t = 2017):
    # return initial + (final - initial)*sp.Heaviside(t - delay, 0)
    if aux is not None:
        final_nuevo = final.subs(final, aux)  
        delayed_final = final_nuevo.subs(t,t-delay)
    else:
        delayed_final = final.subs(t, t - delay)
    return sp.Piecewise(
        (initial, t < delay + initial_t),
        (delayed_final, True)
    )


def print_eqs(ode_list, file_path = "eqs_latex/FS_equations.tex"):
    with open(file_path, "w", encoding="utf-8") as file:
        file.write("STOCKS WITH CONSTANTS SUBSTITUTED")
        counter = 1
        for ode in ode_list:
            file.write(f"\n\nODE {counter}\n")
            file.write(sp.latex(ode))
            counter += 1

sectors = [emission_sector, charging_station_cost_and_profitability_sector, investment_on_charging_stations_sector, charging_station_availability_sector, vehicle_cost_sector, utility_function_sector, vehicle_fleet_sector]
dropped_defaults = {}
dropped_stock_defaults = {}
for sector in sectors:
    dropped_defaults.update(sector.DEFAULT)
    dropped_stock_defaults.update(sector.STOCK_DEFAULTS)


t = sp.symbols("t")
#DEFINE ALL THE STOCKS
UF = sp.Function("UF")(t)   # Utility Function of e-truck
CSUC = sp.Function("CSUC")(t)   # Charging Stations under Construction
FS = sp.Function("FS")(t)   # E-truck Fleet Size
ICS = sp.Function("ICS")(t)   # Installed Charging Stations
PPICS = sp.Function("PPICS")(t)   # Potential Private Investment in Charging Stations
PC = sp.Function("PC")(t)   # Purchase Cost of e-trucks
RDF = sp.Function("RDF")(t)   # R&D Funds of e-trucks
TM = sp.Function("TM")(t)   # Technology Maturity of e-truck
TTFS = sp.Function("TTFS")(t)   # Total Truck Fleet Size
# EXTRA STOCKS
APCS = sp.Function("APCS")(t)   # Average Power of Charging Stations
PGICS = sp.Function("PGICS")(t)   # Potential Government Investment in Charging Stations
SS = sp.Function("SS")(t) # EXTRA STOCK: Smooth Stock

#DEFINE ALL THE CONSTANTS
goal_of_technology_maturity_fund, purchase_cost_of_diesel_truck, learning_effect_delay = sp.symbols("goal_of_technology_maturity_fund purchase_cost_of_diesel_truck learning_effect_delay")
time_to_perceived_utility = sp.symbols("time_to_perceived_utility") #CIU
weight_availability, weight_awareness, weight_maturity = sp.symbols("weight_availability weight_awareness weight_maturity") #a
average_mileage_per_vehicle_per_year, average_consumption_per_km_for_etruck = sp.symbols("average_mileage_per_vehicle_per_year average_consumption_per_km_for_etruck") #e
total_hours_in_a_year = sp.symbols("total_hours_in_a_year") #f
mistrust_effect = sp.symbols("mistrust_effect") #c
time_to_build_a_charging_station = sp.symbols("time_to_build_a_charging_station") #FCS
time_to_investment_for_private_sector = sp.symbols("time_to_investment_for_private_sector") #a1
sensitivity_coefficient_for_charging_subsidy = sp.symbols("sensitivity_coefficient_for_charging_subsidy") #e1
construction_cost_per_kw = sp.symbols("construction_cost_per_kw") #c1
etruck_lifetime = sp.symbols("etruck_lifetime") #FS
initial_etruck_fleet_size = sp.symbols("initial_etruck_fleet_size") #FS
sensitivity_coefficient_for_vehicle_subsidy = sp.symbols("sensitivity_coefficient_for_vehicle_subsidy") #h2
maintenance_cost_per_km_for_etruck = sp.symbols("maintenance_cost_per_km_for_etruck") #i2
margin_of_charging_providers_for_electricity_price = sp.symbols("margin_of_charging_providers_for_electricity_price") #m2
sensitivity_coefficient_for_price_of_electricity = sp.symbols("sensitivity_coefficient_for_price_of_electricity") #n2
lifetime_of_a_station, time_unit = sp.symbols("lifetime_of_a_station time_unit") #s2
discount_rate = sp.symbols("discount_rate") #u2
charging_capex_to_opex_conversion_factor = sp.symbols("charging_capex_to_opex_conversion_factor") #w2
based_utility_for_diesel_truck = sp.symbols("based_utility_for_diesel_truck") #d2
maintenance_cost_per_km_for_diesel_truck = sp.symbols("maintenance_cost_per_km_for_diesel_truck") #zc2
average_consumption_per_km_for_diesel_truck = sp.symbols("average_consumption_per_km_for_diesel_truck") #ze2
sensitivity_coefficient_for_diesel = sp.symbols("sensitivity_coefficient_for_diesel") #zf2
diesel_truck_lifetime = sp.symbols("diesel_truck_lifetime") #zd2
initial_charging_stations = sp.symbols("initial_charging_stations") #ICS
time_to_close_gap_for_private_sector = sp.symbols("time_to_close_gap_for_private_sector") #APICS
onoff_switch_for_considering_future_charging_demand = sp.symbols("onoff_switch_for_considering_future_charging_demand") #a3
timeframe_of_average, planning_horizon = sp.symbols("timeframe_of_average planning_horizon") #d3
ancillary_revenue = sp.symbols("ancillary_revenue") #f3
reluctance_to_invest_rate = sp.symbols("reluctance_to_invest_rate") #DNTI
time_to_spend_rd_funds = sp.symbols("time_to_spend_rd_funds") #RDF
factor_of_gov_investment_on_the_tech_maturity = sp.symbols("factor_of_gov_investment_on_the_tech_maturity") #a5
technology_improvement_per_sek_spent = sp.symbols("technology_improvement_per_sek_spent")
initial_total_truck_fleet_size = sp.symbols("initial_total_truck_fleet_size")
maximum_average_power_of_charging_station = sp.symbols("maximum_average_power_of_charging_station")
adj_time_of_power_of_charging_station = sp.symbols("adj_time_of_power_of_charging_station")
carbon_intensity_of_biofuel, carbon_intensity_of_diesel = sp.symbols("carbon_intensity_of_biofuel carbon_intensity_of_diesel")
switch_for_new_regulation_effect = sp.symbols("switch_for_new_regulation_effect")
kwh_to_litre_converter = sp.symbols("kwh_to_litre_converter")
factor_for_correction_emission = sp.symbols("factor_for_correction_emission")
carbon_intensity_of_electricity__fuel = sp.symbols("carbon_intensity_of_electricity__fuel")
sweden_road_length, ideal_density_of_charging_stations_based_on_eu_regulations = sp.symbols("sweden_road_length ideal_density_of_charging_stations_based_on_eu_regulations")
emission_level_in_2010, emission_reduction_goal_in_2045 = sp.symbols("emission_level_in_2010 emission_reduction_goal_in_2045")
emission_reduction_goal_in_2030 = sp.symbols("emission_reduction_goal_in_2030")
time_to_close_gap_for_gov = sp.symbols("time_to_close_gap_for_gov")

#Lookup tuples
# t_lookup = ([(2017,0)-(2100,1)],(2017,0),(2022.25,0.0570176),(2026.99,0.171053),(2030.93,0.302632),(2033.55,0.5),(2035.97,0.732456),(2040.21,0.859649),(2044.75,0.960526),(2050,1),(2100,1) )
# lookup_list = [t_lookup]

params_dict = {
    time_to_perceived_utility : dropped_defaults["time_to_perceived_utility"],
    time_to_build_a_charging_station : dropped_defaults["time_to_build_a_charging_station"],
    time_to_investment_for_private_sector : dropped_defaults["time_to_investment_for_private_sector"],
    time_to_close_gap_for_private_sector : dropped_defaults["time_to_close_gap_for_private_sector"],
    time_to_spend_rd_funds : dropped_defaults["time_to_spend_rd_funds"],
    time_to_close_gap_for_gov : dropped_defaults["time_to_close_gap_for_gov"],
    time_unit : dropped_defaults["time_unit"],
    initial_etruck_fleet_size : dropped_defaults["initial_etruck_fleet_size"],
    initial_charging_stations : dropped_defaults["initial_charging_stations"],
    initial_total_truck_fleet_size : dropped_defaults["initial_total_truck_fleet_size"],
    sensitivity_coefficient_for_charging_subsidy : dropped_defaults["sensitivity_coefficient_for_charging_subsidy"],
    sensitivity_coefficient_for_vehicle_subsidy : dropped_defaults["sensitivity_coefficient_for_vehicle_subsidy"],
    sensitivity_coefficient_for_price_of_electricity : dropped_defaults["sensitivity_coefficient_for_price_of_electricity"],
    sensitivity_coefficient_for_diesel : dropped_defaults["sensitivity_coefficient_for_diesel"],
    goal_of_technology_maturity_fund : dropped_defaults["goal_of_technology_maturity_fund"],
    purchase_cost_of_diesel_truck : dropped_defaults["purchase_cost_of_diesel_truck"],
    learning_effect_delay : dropped_defaults["learning_effect_delay"],
    weight_availability : dropped_defaults["weight_of_availability"],
    weight_awareness : dropped_defaults["weight_of_awareness"],
    weight_maturity : dropped_defaults["weight_of_maturity"],
    average_mileage_per_vehicle_per_year : dropped_defaults["average_mileage_per_vehicle_per_year"],
    average_consumption_per_km_for_etruck : dropped_defaults["average_consumption_per_km_for_etruck"],
    total_hours_in_a_year : dropped_defaults["total_hours_in_a_year"],
    mistrust_effect : dropped_defaults["mistrust_effect"],
    construction_cost_per_kw : dropped_defaults["construction_cost_per_kw"],
    etruck_lifetime : dropped_defaults["etruck_lifetime"],
    maintenance_cost_per_km_for_etruck : dropped_defaults["maintenance_cost_per_km_for_etruck"],
    margin_of_charging_providers_for_electricity_price : dropped_defaults["margin_of_charging_providers_for_electricity_price"],
    lifetime_of_a_station : dropped_defaults["lifetime_of_a_station"],
    discount_rate : dropped_defaults["discount_rate"],
    charging_capex_to_opex_conversion_factor : dropped_defaults["charging_capex_to_opex_conversion_factor"],
    based_utility_for_diesel_truck : dropped_defaults["based_utility_for_diesel_truck"],
    maintenance_cost_per_km_for_diesel_truck : dropped_defaults["maintenance_cost_per_km_for_diesel_truck"],
    average_consumption_per_km_for_diesel_truck : dropped_defaults["average_consumption_per_km_for_diesel_truck"],
    diesel_truck_lifetime : dropped_defaults["diesel_truck_lifetime"],
    onoff_switch_for_considering_future_charging_demand : dropped_defaults["onoff_switch_for_considering_future_charging_demand"],
    timeframe_of_average : dropped_defaults["timeframe_of_average"],
    planning_horizon : dropped_defaults["planning_horizon"],
    ancillary_revenue : dropped_defaults["ancillary_revenue"],
    reluctance_to_invest_rate : dropped_defaults["reluctance_to_invest_rate"],
    factor_of_gov_investment_on_the_tech_maturity : dropped_defaults["factor_of_gov_investment_on_the_tech_maturity"],
    technology_improvement_per_sek_spent : dropped_defaults["technology_improvement_per_sek_spent"],
    maximum_average_power_of_charging_station: dropped_defaults["maximum_average_power_of_charging_station"],
    adj_time_of_power_of_charging_station : dropped_defaults["adj_time_of_power_of_charging_station"],
    carbon_intensity_of_biofuel : dropped_defaults["carbon_intensity_of_biofuel"],
    carbon_intensity_of_diesel : dropped_defaults["carbon_intensity_of_diesel"],
    switch_for_new_regulation_effect : dropped_defaults["swich_for_new_regulation_effect"],
    kwh_to_litre_converter : dropped_defaults["kwh_to_litre_converter"],
    factor_for_correction_emission : dropped_defaults["factor_for_correction_emission"],
    carbon_intensity_of_electricity__fuel : dropped_defaults["carbon_intensity_of_electricity_fuel"],
    sweden_road_length : dropped_defaults["sweden_road_lenght"],
    ideal_density_of_charging_stations_based_on_eu_regulations : dropped_defaults["ideal_density_of_charging_stations_based_on_eu_regulations"],
    emission_level_in_2010: dropped_defaults["emission_level_in_2010"],
    emission_reduction_goal_in_2045 : dropped_defaults["emission_reduction_goal_in_2045"],
    emission_reduction_goal_in_2030 : dropped_defaults["emission_reduction_goal_in_2030"],
}

#DEFINE THE INPUTS
inputs_list = [
    sensitivity_coefficient_for_price_of_electricity,
    sensitivity_coefficient_for_charging_subsidy,
    onoff_switch_for_considering_future_charging_demand,
    sensitivity_coefficient_for_vehicle_subsidy,
    factor_of_gov_investment_on_the_tech_maturity,
    sensitivity_coefficient_for_diesel
]
print("CREATING SIMBOLIC EQUATIONS")

'''1. PURCHASE COST OF E-TRUCKS (PC)'''
#Define aux variables
a4, b4 = sp.symbols("a4 b4")
PC_arg = sp.symbols("PC_arg")
#Define the equations
pc_aux_eqs = [
    #Aux variables
    sp.Eq(a4, TM / goal_of_technology_maturity_fund),
    sp.Eq(b4, PC / purchase_cost_of_diesel_truck),
    sp.Eq(PC_arg, -a4 * b4/learning_effect_delay)
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
pc_aux = {eq.lhs: eq.rhs for eq in pc_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
pc_aux_expr = PC_arg
while pc_aux_expr.has(*pc_aux.keys()):
    pc_aux_expr = pc_aux_expr.xreplace(pc_aux)
pc_ode = sp.Eq(sp.Derivative(PC, t), (PC_arg).subs({PC_arg: pc_aux_expr}))
pc_ode_num = pc_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(pc_ode)
# sp.pprint(pc_ode_num)
print("· - - - - - - - - - - -")

'''2. UTILITY FUNCTION OF E-TRUCK (UF)'''
#Define aux variables
a,b,c,d,e,f,g,h = sp.symbols("a b c d e f g h")
UF_arg = sp.symbols("UF_arg")
#Define the equations
uf_aux_eqs = [
    #Aux variables
    sp.Eq(f, APCS * total_hours_in_a_year),
    sp.Eq(h, FS/TTFS),
    sp.Eq(g, lookup_g(h)),
    sp.Eq(e, (FS * average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck) / (f * g)),
    sp.Eq(b, sp.Max(0, sp.Min(1e5, ICS * 1e5 / e))),
    sp.Eq(c, sp.Min(1e5, 1e5 * (1 - mistrust_effect) * h)),
    sp.Eq(d, sp.Min(1e5, 1e5 * TM / goal_of_technology_maturity_fund)),
    sp.Eq(a, (b**weight_availability) * (c**weight_awareness) * (d**weight_maturity)/1e3),
    sp.Eq(UF_arg, (a-UF)/time_to_perceived_utility),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
uf_aux = {eq.lhs: eq.rhs for eq in uf_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
uf_aux_expr = UF_arg
while uf_aux_expr.has(*uf_aux.keys()):
    uf_aux_expr = uf_aux_expr.xreplace(uf_aux)
uf_ode = sp.Eq(sp.Derivative(UF, t), (UF_arg).subs({UF_arg: uf_aux_expr}))
uf_ode_num = uf_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(uf_ode)
# sp.pprint(uf_ode_num)
print("· · - - - - - - - - - -")

'''3. CHARGING STATIONS UNDER CONSTRUCTION (CSUC)'''
#Define aux variables
a1,b1,c1,d1,e1 = sp.symbols("a1 b1 c1 d1 e1")
CSUC_arg = sp.symbols("CSUC_arg")
#Define the equations
csuc_aux_eqs = [
    #Aux variables
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(e1, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))),
    sp.Eq(c1, APCS * construction_cost_per_kw),
    sp.Eq(d1, (c1 * e1) / (c1 * (1 - e1))),
    sp.Eq(a1, PPICS/time_to_investment_for_private_sector),
    sp.Eq(b1, sp.Piecewise(
        (a1*d1, PGICS > 0),
        (0, True)
    )),
    sp.Eq(CSUC_arg, (a1+ b1)/c1 - CSUC/time_to_build_a_charging_station),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
csuc_aux = {eq.lhs: eq.rhs for eq in csuc_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
csuc_aux_expr = CSUC_arg
while csuc_aux_expr.has(*csuc_aux.keys()):
    csuc_aux_expr = csuc_aux_expr.xreplace(csuc_aux)
csuc_ode = sp.Eq(sp.Derivative(CSUC, t), (CSUC_arg).subs({CSUC_arg: csuc_aux_expr}))
csuc_ode_num = csuc_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(csuc_ode)
# sp.pprint(csuc_ode_num)
print("· · · - - - - - - - - -")


'''4. E-TRUCK FLEET SIZE (FS)'''
#Define aux variables
ES = sp.symbols("ES")
TTS = sp.symbols("TTS")
a2,b2,c2,d2,e2,f2,g2,h2,i2,j2,k2,l2,m2,n2,o2,p2,q2,r2,s2,t2,u2,v2,w2,y2,z2,za2,zb2,zc2,zd2,ze2,zf2 = sp.symbols("a2 b2 c2 d2 e2 f2 g2 h2 i2 j2 k2 l2 m2 n2 o2 p2 q2 r2 s2 t2 u2 v2 w2 y2 z2 za2 zb2 zc2 zd2 ze2 zf2")
f,g = sp.symbols("f g")
#Define the equations
fs_aux_eqs = [
    #Aux variables
    sp.Eq(l2, (average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * FS) / sp.Max(1e-9, ICS)),
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(z2, lookup_g(h)),
    sp.Eq(f, APCS * total_hours_in_a_year), #UF
    sp.Eq(y2, sp.Min(z2, l2/f)),
    sp.Eq(q2, f * y2),
    sp.Eq(n2, (0.0415 * t - 83.286) * sensitivity_coefficient_for_price_of_electricity),
    sp.Eq(v2, q2 * n2),
    sp.Eq(c1, APCS * construction_cost_per_kw), #CSUC
    sp.Eq(w2, charging_capex_to_opex_conversion_factor * c1),
    sp.Eq(p2, v2 + w2),
    sp.Eq(u2, 1/(1+discount_rate)),
    sp.Eq(s2, u2 * time_unit * (1-u2)**(lifetime_of_a_station/time_unit)/(1-u2)),
    sp.Eq(t2, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))),
    sp.Eq(r2, c1 * (1-t2)),
    sp.Eq(o2, r2 / s2),
    sp.Eq(m2, sp.Min(5 * n2, (o2 + p2)/q2 * (1 + margin_of_charging_providers_for_electricity_price))),
    sp.Eq(k2, average_consumption_per_km_for_etruck * m2),
    sp.Eq(i2, (k2+maintenance_cost_per_km_for_etruck) * average_mileage_per_vehicle_per_year),
    sp.Eq(j2, u2 * time_unit * (1-u2)**(etruck_lifetime/time_unit)/(1-u2)),
    sp.Eq(g2, i2 * j2),
    sp.Eq(h2, sp.Max(0, 0.4 * (1-h) * sensitivity_coefficient_for_vehicle_subsidy)),
    sp.Eq(f2, PC - (h2 * (PC - purchase_cost_of_diesel_truck))),
    sp.Eq(e2, f2 + g2),
    sp.Eq(c2, UF/e2),
    sp.Eq(zf2, (0.286 * t - 562.16) * sensitivity_coefficient_for_diesel),
    sp.Eq(ze2, average_consumption_per_km_for_diesel_truck * zf2),
    sp.Eq(zc2, (ze2+maintenance_cost_per_km_for_diesel_truck) * average_mileage_per_vehicle_per_year),
    sp.Eq(zd2, u2 * time_unit * (1-u2)**(diesel_truck_lifetime/time_unit)/(1-u2)),
    sp.Eq(zb2, zc2 * zd2),
    sp.Eq(za2, purchase_cost_of_diesel_truck + zb2),
    sp.Eq(d2, based_utility_for_diesel_truck/za2),
    sp.Eq(b2, (sp.Max(1e-9, c2))/(sp.Max(1e-9, d2))),
    sp.Eq(a2, sp.Piecewise(
        (1, 1 <= b2),
        (b2, True)
    )),
    sp.Eq(TTS, (148.556 * t - 292712)), #TTFS
    sp.Eq(ES, TTS * a2)
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
fs_aux = {eq.lhs: eq.rhs for eq in fs_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
fs_aux_expr = ES
while fs_aux_expr.has(*fs_aux.keys()):
    fs_aux_expr = fs_aux_expr.xreplace(fs_aux)
fs_ode = sp.Eq(sp.Derivative(FS, t), (ES - delay(ES, etruck_lifetime, initial_etruck_fleet_size/etruck_lifetime, t, fs_aux_expr)).subs({ES: fs_aux_expr}))
fs_ode_num = fs_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# print("HERE!!")
# sp.pprint(fs_ode)
# sp.pprint(fs_ode_num)
print("· · · · - - - - - - - -")


'''5. INSTALLED CHARGING STATIONS (ICS)'''
#Define aux variables
ICS_arg = sp.symbols("ICS_arg")
#Define equations
ics_aux_eqs = [
    #Aux variables
    sp.Eq(ICS_arg, CSUC/time_to_build_a_charging_station - delay(CSUC/time_to_build_a_charging_station, lifetime_of_a_station, initial_charging_stations/lifetime_of_a_station, t)),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
ics_aux = {eq.lhs: eq.rhs for eq in ics_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
ics_aux_expr = ICS_arg
while ics_aux_expr.has(*ics_aux.keys()):
    ics_aux_expr = ics_aux_expr.xreplace(ics_aux)
ics_ode = sp.Eq(sp.Derivative(ICS, t), (ICS_arg).subs({ICS_arg: ics_aux_expr}))
ics_ode_num = ics_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(ics_ode)
# sp.pprint(ics_ode_num)
print("· · · · · - - - - - - -")

'''6. POTENTIAL PRIVATE INVESTMENT IN CHARGING STATIONS (PPICS)'''
#Define aux variables
a3,b3,c3,d3,e3,f3,g3 = sp.symbols("a3 b3 c3 d3 e3 f3 g3")
APICS, AcPICS, DNTI = sp.symbols("APICS AcPICS DNTI")
PPICS_arg = sp.symbols("PPICS_arg")
#Define the equations
ppics_aux_eqs = [
    #Aux variables
    sp.Eq(l2, (average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * FS) / sp.Max(1e-9, ICS)), #FS
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(z2, lookup_g(h)), #FS
    sp.Eq(f, APCS * total_hours_in_a_year), #UF
    sp.Eq(y2, sp.Min(z2, l2/f)), #FS
    sp.Eq(q2, f * y2), #FS
    sp.Eq(n2, (0.0415 * t - 83.286) * sensitivity_coefficient_for_price_of_electricity), #FS
    sp.Eq(v2, q2 * n2), #FS
    sp.Eq(c1, APCS * construction_cost_per_kw), #CSUC
    sp.Eq(w2, charging_capex_to_opex_conversion_factor * c1), #FS
    sp.Eq(p2, v2 + w2), #FS
    sp.Eq(u2, 1/(1+discount_rate)), #FS
    sp.Eq(s2, u2 * time_unit * (1-u2)**(lifetime_of_a_station/time_unit)/(1-u2)), #FS
    sp.Eq(t2, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))), #FS
    sp.Eq(r2, c1 * (1-t2)), #FS
    sp.Eq(o2, r2 / s2), #FS
    sp.Eq(m2, sp.Min(5 * n2, (o2 + p2)/q2 * (1 + margin_of_charging_providers_for_electricity_price))), #FS
    sp.Eq(g3, q2 * m2),
    sp.Eq(f3, g3 + ancillary_revenue),
    sp.Eq(e3, (f3 - p2) * s2 / r2),
    sp.Eq(c3, lookup_c3(e3)),
    sp.Eq(e1, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))), #CSUC
    sp.Eq(b3, c1 * (1-e1)),
    sp.Eq(d3, SS * average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * planning_horizon / (f*z2)),
    sp.Eq(e, FS * average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck / (f * z2)), #UF
    sp.Eq(a3, sp.Max(0, e + (d3 * onoff_switch_for_considering_future_charging_demand) - ICS)),
    sp.Eq(APICS, (a3*b3*c3/time_to_close_gap_for_private_sector)),
    sp.Eq(AcPICS, (PPICS/time_to_investment_for_private_sector)),
    sp.Eq(DNTI, (PPICS*reluctance_to_invest_rate)),
    sp.Eq(PPICS_arg, APICS - (AcPICS + DNTI)),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
ppics_aux = {eq.lhs: eq.rhs for eq in ppics_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
ppics_aux_expr = PPICS_arg
while ppics_aux_expr.has(*ppics_aux.keys()):
    ppics_aux_expr = ppics_aux_expr.xreplace(ppics_aux)
ppics_ode = sp.Eq(sp.Derivative(PPICS, t), (PPICS_arg).subs({PPICS_arg : ppics_aux_expr}))
ppics_ode_num = ppics_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(ppics_ode)
# print("HERE!!")
# sp.pprint(ppics_ode_num)
print("· · · · · · - - - - - -")

'''7. R&D FUND OF E-TRUCKS (RDF)'''
#Define aux variables
a5, b5, c5, d5, e5, f5, g5, h5 = sp.symbols("a5 b5 c5 d5 e5 f5 g5 h5")
RDF_arg = sp.symbols("RDF_arg")
#Define the equations
rdf_aux_eqs = [
    #Aux variables
    sp.Eq(l2, (average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * FS) / sp.Max(1e-9, ICS)), #FS
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(z2, lookup_g(h)), #FS
    sp.Eq(f, APCS * total_hours_in_a_year), #UF
    sp.Eq(y2, sp.Min(z2, l2/f)), #FS
    sp.Eq(q2, f * y2), #FS
    sp.Eq(n2, (0.0415 * t - 83.286) * sensitivity_coefficient_for_price_of_electricity), #FS
    sp.Eq(v2, q2 * n2), #FS
    sp.Eq(c1, APCS * construction_cost_per_kw), #CSUC
    sp.Eq(w2, charging_capex_to_opex_conversion_factor * c1), #FS
    sp.Eq(p2, v2 + w2), #FS
    sp.Eq(u2, 1/(1+discount_rate)), #FS
    sp.Eq(s2, u2 * time_unit * (1-u2)**(lifetime_of_a_station/time_unit)/(1-u2)), #FS
    sp.Eq(t2, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))), #FS
    sp.Eq(r2, c1 * (1-t2)), #FS
    sp.Eq(o2, r2 / s2), #FS
    sp.Eq(m2, sp.Min(5 * n2, (o2 + p2)/q2 * (1 + margin_of_charging_providers_for_electricity_price))), #FS
    sp.Eq(k2, average_consumption_per_km_for_etruck * m2), #FS
    sp.Eq(i2, (k2+maintenance_cost_per_km_for_etruck) * average_mileage_per_vehicle_per_year), #FS
    sp.Eq(j2, u2 * time_unit * (1-u2)**(etruck_lifetime/time_unit)/(1-u2)), #FS
    sp.Eq(g2, i2 * j2), #FS
    sp.Eq(h2, sp.Max(0, 0.4 * (1-h) * sensitivity_coefficient_for_vehicle_subsidy)), #FS
    sp.Eq(f2, PC - (h2 * (PC - purchase_cost_of_diesel_truck))), #FS
    sp.Eq(e2, f2 + g2), #FS
    sp.Eq(c2, UF/e2), #FS
    sp.Eq(zf2, (0.286 * t - 562.16) * sensitivity_coefficient_for_diesel), #FS
    sp.Eq(ze2, average_consumption_per_km_for_diesel_truck * zf2), #FS
    sp.Eq(zc2, (ze2+maintenance_cost_per_km_for_diesel_truck) * average_mileage_per_vehicle_per_year), #FS
    sp.Eq(zd2, u2 * time_unit * (1-u2)**(diesel_truck_lifetime/time_unit)/(1-u2)), #FS
    sp.Eq(zb2, zc2 * zd2), #FS
    sp.Eq(za2, purchase_cost_of_diesel_truck + zb2), #FS
    sp.Eq(d2, based_utility_for_diesel_truck/za2), #FS
    sp.Eq(b2, (sp.Max(1e-9, c2))/(sp.Max(1e-9, d2))), #FS
    sp.Eq(a2, lookup_a2(b2)), #FS
    # sp.Eq(h5, 1 - sp.Heaviside(t - 2040, 1) * sp.Heaviside(0.1 - g, 1)),
    sp.Eq(h5, sp.Piecewise(
        (0, sp.And(t >= 2040, h <= 0.1)),
        (1, True)
    )),
    sp.Eq(a4, TM/goal_of_technology_maturity_fund), #PC
    sp.Eq(g5, 0.015 * (1-a4)),
    sp.Eq(TTS, (148.556 * t - 292712)),
    sp.Eq(ES, TTS * a2),
    sp.Eq(f5, TTS - ES),
    sp.Eq(d5, f5 * purchase_cost_of_diesel_truck * g5 * h5),
    sp.Eq(e5, 0.035 * (1-a4)),
    sp.Eq(c5, ES * PC * e5),
    sp.Eq(b5, c5 + d5),
    sp.Eq(a5, b5 * factor_of_gov_investment_on_the_tech_maturity * a4),
    sp.Eq(RDF_arg, a5 + b5 - RDF/time_to_spend_rd_funds)
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
rdf_aux = {eq.lhs: eq.rhs for eq in rdf_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
rdf_aux_expr = RDF_arg
while rdf_aux_expr.has(*rdf_aux.keys()):
    rdf_aux_expr = rdf_aux_expr.xreplace(rdf_aux)
rdf_ode = sp.Eq(sp.Derivative(RDF, t), (RDF_arg).subs({RDF_arg : rdf_aux_expr}))
rdf_ode_num = rdf_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(rdf_ode)
# print("HERE!!")
# sp.pprint(rdf_ode_num)
print("· · · · · · · - - - - -")

'''8. TECHNOLOGY MATURITY OF E-TRUCK (TM)'''
#Define aux variables
RDS = sp.symbols("RDS")
#Define equations
tm_aux_eqs = [
    sp.Eq(RDS, RDF/time_to_spend_rd_funds),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
tm_aux = {eq.lhs: eq.rhs for eq in tm_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
tm_aux_expr = RDS
while tm_aux_expr.has(*tm_aux.keys()):
    tm_aux_expr = tm_aux_expr.xreplace(tm_aux)
tm_ode = sp.Eq(sp.Derivative(TM, t), (RDS * technology_improvement_per_sek_spent).subs({RDS: tm_aux_expr}))
tm_ode_num = tm_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(tm_ode)
# sp.pprint(tm_ode_num)
print("· · · · · · · · - - - -")

'''9. TOTAL TRUCK FLEET SIZE (TTFS)'''
#Define aux variables
TTS = sp.symbols("TTS")
#Define equations
ttfs_aux_eqs = [
    #Aux variables
    sp.Eq(TTS, 148.556 * t - 292712)
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
ttfs_aux = {eq.lhs: eq.rhs for eq in ttfs_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
ttfs_aux_expr = TTS
while ttfs_aux_expr.has(*ttfs_aux.keys()):
    ttfs_aux_expr = ttfs_aux_expr.xreplace(ttfs_aux)
ttfs_ode = sp.Eq(sp.Derivative(TTFS, t), (TTS - delay(TTS, diesel_truck_lifetime, initial_total_truck_fleet_size/diesel_truck_lifetime, t, ttfs_aux_expr)).subs({TTS: ttfs_aux_expr}))
ttfs_ode_num = ttfs_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(ttfs_ode)
# sp.pprint(ttfs_ode_num)
print("· · · · · · · · · - - -")

'''10. AVERAGE POWER OF CHARGING STATION (APCS)'''
#Define aux variables
IAPCS = sp.symbols("IAPCS")
a7, b7 = sp.symbols("a7(t) b7")
#Define equations
apcs_aux_eqs = [
    #Aux variables
    sp.Eq(a7, lookup_a7(t)),
    sp.Eq(b7, maximum_average_power_of_charging_station - APCS),
    sp.Eq(IAPCS, a7 * b7 / adj_time_of_power_of_charging_station),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
apcs_aux = {eq.lhs: eq.rhs for eq in apcs_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
apcs_aux_expr = IAPCS
while apcs_aux_expr.has(*apcs_aux.keys()):
    apcs_aux_expr = apcs_aux_expr.xreplace(apcs_aux)
apcs_ode = sp.Eq(sp.Derivative(APCS, t), (IAPCS).subs({IAPCS: apcs_aux_expr}))
apcs_ode_num = apcs_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(apcs_ode)
# sp.pprint(apcs_ode_num)
print("· · · · · · · · · · - -")


'''11. POTENTIAL GOV INVESTMENT IN CHARGING STATIONS (PGICS)'''
#Define aux variables
AGICS, AcGICS = sp.symbols("AGICS AcGICS")
a6,b6,c6,d6,e6,f6,g6,h6,i6,j6,k6,l6,m6,n6,o6,p6 = sp.symbols("a6 b6 c6 d6 e6 f6 g6 h6 i6 j6 k6 l6 m6 n6 o6 p6")
o6_false = sp.symbols("o6_false")
AGICS_false_1, AGICS_false_2 = sp.symbols("AGICS_false_1 AGICS_false_2")
PGICS_arg = sp.symbols("PGICS_arg")
#Define equations
pgics_aux_eqs = [
    #Aux variables
    # sp.Eq(o6_false, ((0.305 - (1.7606 * t - 3534.5)/100) * (sp.DiracDelta(t - 2022) + sp.DiracDelta(t - 2023)) + (1.7606 * t - 3534.5)/100)),
    # sp.Eq(o6, (0.06 - o6_false) * sp.Heaviside(t - 2024,1) + o6_false),
    sp.Eq(o6, sp.Piecewise(
        (0.06, t >= 2024), 
        (0.305, sp.Or( sp.Eq(t, 2022), sp.Eq(t, 2023))), 
        ((1.7606 * t - 3534.5)/100, True)
    )),
    # sp.Eq(n6, sp.Min(1, ((1.7606 * t - 3534.5)/100 - (4.4667 * t - 9000.5)/100) * sp.Heaviside(2021 - t, 1) + (4.4667 * t - 9000.5)/100)),
    sp.Eq(n6, sp.Min(1, sp.Piecewise(
        ((1.7606 * t - 3534.5)/100,t <= 2021), 
        ((4.4667 * t - 9000.5)/100, True))
    )),
    # sp.Eq(m6, (sp.Min(1,n6/((1-carbon_intensity_of_biofuel)/carbon_intensity_of_diesel)) - sp.Min(1,o6/((1-carbon_intensity_of_biofuel)/carbon_intensity_of_diesel))) * sp.DiracDelta(switch_for_new_regulation_effect) + sp.Min(1,o6/((1-carbon_intensity_of_biofuel)/carbon_intensity_of_diesel))),
    sp.Eq(m6, sp.Piecewise(
        (sp.Min(1,n6/((1-carbon_intensity_of_biofuel)/carbon_intensity_of_diesel)), sp.Eq(switch_for_new_regulation_effect, 0)),
        (sp.Min(1,o6/((1-carbon_intensity_of_biofuel)/carbon_intensity_of_diesel)), True)
    )),
    sp.Eq(i6, (m6*carbon_intensity_of_biofuel + (1-m6)*carbon_intensity_of_diesel)/kwh_to_litre_converter),
    sp.Eq(l6, average_mileage_per_vehicle_per_year * average_consumption_per_km_for_diesel_truck),
    sp.Eq(j6, l6 * kwh_to_litre_converter),
    sp.Eq(k6, sp.Max(0, TTFS-FS)),
    sp.Eq(h6, j6 * k6),
    sp.Eq(g6, h6 * i6 * factor_for_correction_emission),
    sp.Eq(f6, average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * FS * carbon_intensity_of_electricity__fuel),
    sp.Eq(a6, f6 + g6),
    sp.Eq(p6, sweden_road_length * ideal_density_of_charging_stations_based_on_eu_regulations),
    sp.Eq(d6, sp.Max(0, p6 - ICS)),
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(e1, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))),
    sp.Eq(c1, APCS * construction_cost_per_kw), #CSUC
    sp.Eq(e6, c1 * e1),
    sp.Eq(c6, emission_level_in_2010 * (1-emission_reduction_goal_in_2045)),
    sp.Eq(b6, emission_level_in_2010 * (1-emission_reduction_goal_in_2030)),
    # sp.Eq(AGICS_false_2, sp.Max(0,(d6*e6) - PGICS/time_to_close_gap_for_gov)),
    # sp.Eq(AGICS_false_1, (0 - AGICS_false_2) * sp.Heaviside(2045 - t,1) + AGICS_false_2),
    # sp.Eq(AGICS, (0 - AGICS_false_1) * sp.Heaviside(2030 - t,1) + AGICS_false_1),
    sp.Eq(AGICS, sp.Piecewise(
        (0, sp.And((t <= 2030), (a6 <= b6))),
        (0, sp.And((t <= 2045), (a6 <= c6))),
        (sp.Max(0,(d6*e6) - PGICS)/time_to_close_gap_for_gov, True)
    )),
    sp.Eq(AcPICS, (PPICS/time_to_investment_for_private_sector)),
    sp.Eq(d1, (c1 * e1) / (c1 * (1 - e1))),
    # sp.Eq(AcGICS, (AcPICS * d1) * sp.Heaviside(PGICS, 0)),
    sp.Eq(AcGICS, sp.Piecewise(
        (AcPICS * d1, PGICS > 0),
        (0, True)
    )),
    sp.Eq(PGICS_arg, AGICS - AcGICS),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
pgics_aux = {eq.lhs: eq.rhs for eq in pgics_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
pgics_aux_expr = PGICS_arg
while pgics_aux_expr.has(*pgics_aux.keys()):
    pgics_aux_expr = pgics_aux_expr.xreplace(pgics_aux)
pgics_ode = sp.Eq(sp.Derivative(PGICS, t), (PGICS_arg).subs({PGICS_arg: pgics_aux_expr}))
pgics_ode_num = pgics_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(pgics_ode)
# sp.pprint(pgics_ode_num)
print("· · · · · · · · · · · -")

'''12. SMOOTH STOCK (SS)'''
#Define aux variables
SS_args = sp.symbols("SS_args")
#Define equations
ss_aux_eqs = [
    #Aux variables
    sp.Eq(l2, (average_mileage_per_vehicle_per_year * average_consumption_per_km_for_etruck * FS) / sp.Max(1e-9, ICS)), #FS
    sp.Eq(h, FS/TTFS), #UF
    sp.Eq(z2, lookup_g(h)), #FS
    sp.Eq(f, APCS * total_hours_in_a_year), #UF
    sp.Eq(y2, sp.Min(z2, l2/f)), #FS
    sp.Eq(q2, f * y2), #FS
    sp.Eq(n2, (0.0415 * t - 83.286) * sensitivity_coefficient_for_price_of_electricity), #FS
    sp.Eq(v2, q2 * n2), #FS
    sp.Eq(c1, APCS * construction_cost_per_kw), #CSUC
    sp.Eq(w2, charging_capex_to_opex_conversion_factor * c1), #FS
    sp.Eq(p2, v2 + w2), #FS
    sp.Eq(u2, 1/(1+discount_rate)), #FS
    sp.Eq(s2, u2 * time_unit * (1-u2)**(lifetime_of_a_station/time_unit)/(1-u2)), #FS
    sp.Eq(t2, sp.Max(0, sp.Min(0.99, 0.7 * (1-h) * sensitivity_coefficient_for_charging_subsidy))), #FS
    sp.Eq(r2, c1 * (1-t2)), #FS
    sp.Eq(o2, r2 / s2), #FS
    sp.Eq(m2, sp.Min(5 * n2, (o2 + p2)/q2 * (1 + margin_of_charging_providers_for_electricity_price))), #FS
    sp.Eq(k2, average_consumption_per_km_for_etruck * m2), #FS
    sp.Eq(i2, (k2+maintenance_cost_per_km_for_etruck) * average_mileage_per_vehicle_per_year), #FS
    sp.Eq(j2, u2 * time_unit * (1-u2)**(etruck_lifetime/time_unit)/(1-u2)), #FS
    sp.Eq(g2, i2 * j2), #FS
    sp.Eq(h2, sp.Max(0, 0.4 * (1-h) * sensitivity_coefficient_for_vehicle_subsidy)), #FS
    sp.Eq(f2, PC - (h2 * (PC - purchase_cost_of_diesel_truck))), #FS
    sp.Eq(e2, f2 + g2), #FS
    sp.Eq(c2, UF/e2), #FS
    sp.Eq(zf2, (0.286 * t - 562.16) * sensitivity_coefficient_for_diesel), #FS
    sp.Eq(ze2, average_consumption_per_km_for_diesel_truck * zf2), #FS
    sp.Eq(zc2, (ze2+maintenance_cost_per_km_for_diesel_truck) * average_mileage_per_vehicle_per_year), #FS
    sp.Eq(zd2, u2 * time_unit * (1-u2)**(diesel_truck_lifetime/time_unit)/(1-u2)), #FS
    sp.Eq(zb2, zc2 * zd2), #FS
    sp.Eq(za2, purchase_cost_of_diesel_truck + zb2), #FS
    sp.Eq(d2, based_utility_for_diesel_truck/za2), #FS
    sp.Eq(b2, (sp.Max(1e-9, c2))/(sp.Max(1e-9, d2))), #FS
    sp.Eq(a2, lookup_a2(b2)), #FS
    sp.Eq(TTS, (148.556 * t - 292712)),
    sp.Eq(ES, TTS * a2),
    sp.Eq(SS_args, (ES - SS)/timeframe_of_average),
]
# DEFINE AUXILIARY VARIABLE SUBSTITUTIONS
ss_aux = {eq.lhs: eq.rhs for eq in ss_aux_eqs}
# RECURSIVELY SUBSTITUTE AUXILIARY VARIABLES
ss_aux_expr = SS_args
while ss_aux_expr.has(*ss_aux.keys()):
    ss_aux_expr = ss_aux_expr.xreplace(ss_aux)
ss_ode = sp.Eq(sp.Derivative(SS, t), (SS_args).subs({SS_args: ss_aux_expr}))
ss_ode_num = ss_ode.subs({param:value for param,value in params_dict.items() if str(param) not in str(inputs_list)})
# sp.pprint(apcs_ode)
# print("HEY!!")
# sp.pprint(ss_ode_num)

ode_list = [pc_ode_num,
            uf_ode_num,
            csuc_ode_num,
            fs_ode_num,
            ics_ode_num,
            ppics_ode_num,
            rdf_ode_num,
            tm_ode_num,
            ttfs_ode_num,
            apcs_ode_num,
            pgics_ode_num,
            ss_ode_num]
# print_eqs(ode_list)

print("FINISHED SIMBOLIC EQUATIONS")

#%&#%&#%&#%&#%&#%&#%&#%&#%&#%&
# STATE SPACE REPRESENTATION
#%&#%&#%&#%&#%&#%&#%&#%&#%&#%&
"""
PC = x1 | UF = x2 | CSUC = x3 | FS = x4 | ICS = x5 | PPICS = x6 | RDF = x7 | TM = x8 | TTFS = x9 | APCS = x10 | PGICS = x11 | SS = x12
"""

# # 1. TURN THE ODEs INTO A NUMERIC FUNCTION
# x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12 = sp.symbols("x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12")
# states = [x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12]
# state_funcs = [PC, UF, CSUC, FS, ICS, PPICS, RDF, TM, TTFS, APCS, PGICS, SS]

# # Replace X(t) AND the delayed X(t - tau) by one plain symbol.
# # This is the "steady-state delay" assumption: X(t - tau) ~ X.
# def to_symbols(expr):
#     for f, s in zip(state_funcs, states):
#         expr = expr.replace(
#             lambda e, f=f: isinstance(e, AppliedUndef) and e.func == f.func,
#             lambda e, s=s: s,
#         )
#     return expr


# param_values = {p: v for p, v in params_dict.items() if p not in inputs_list}
# args_base = [t, *states, *inputs_list]

# def topo_sort(eqs):
#     """Order equations so every symbol is computed before it is used."""
#     lhs_set = {e.lhs for e in eqs}
#     remaining, done, ordered = list(eqs), set(), []
#     while remaining:
#         progressed = False
#         for e in list(remaining):
#             deps = (e.rhs.free_symbols & lhs_set) - {e.lhs}
#             if deps <= done:
#                 ordered.append(e); done.add(e.lhs)
#                 remaining.remove(e); progressed = True
#         if not progressed:
#             raise ValueError(f"circular dependency among: {[e.lhs for e in remaining]}")
#     return ordered

# def build_chain(aux_eqs):
#     eqs = topo_sort(aux_eqs)
#     lhs = [e.lhs for e in eqs]
#     fns = []
#     for e in eqs:
#         expr = to_symbols(e.rhs.subs(param_values))
#         fns.append(sp.lambdify([*args_base, *lhs], expr, modules="math"))
#     return lhs, fns

# def eval_chain(chain, tt, x, u):
#     lhs, fns = chain
#     v = [0.0] * len(lhs)
#     for i, f in enumerate(fns):
#         v[i] = f(tt, *x, *u, *v)
#     return dict(zip(lhs, v))

# chains = {
#     "PC":    (build_chain(pc_aux_eqs),    PC_arg),
#     "UF":    (build_chain(uf_aux_eqs),    UF_arg),
#     "CSUC":  (build_chain(csuc_aux_eqs),  CSUC_arg),
#     "FS":    (build_chain(fs_aux_eqs),    ES),
#     "PPICS": (build_chain(ppics_aux_eqs), PPICS_arg),
#     "RDF":   (build_chain(rdf_aux_eqs),   RDF_arg),
#     "APCS":  (build_chain(apcs_aux_eqs),  IAPCS),
#     "PGICS": (build_chain(pgics_aux_eqs), PGICS_arg),
#     "SS":    (build_chain(ss_aux_eqs),    SS_args),
# }
# print("chains built")


# P = {str(k): v for k, v in params_dict.items()}   # plain numeric parameters by name
# T0 = 2017

# def val(name, tt, x, u):
#     chain, sym = chains[name]
#     return eval_chain(chain, tt, x, u)[sym]

# def rhs_num(tt, x, u):
#     tau_e  = P["etruck_lifetime"]
#     tau_d  = P["diesel_truck_lifetime"]
#     tau_s  = P["lifetime_of_a_station"]

#     ES      = val("FS", tt, x, u)
#     ES_del  = (P["initial_etruck_fleet_size"] / tau_e) if tt < T0 + tau_e \
#               else val("FS", tt - tau_e, x, u)

#     CS_in   = x[2] / P["time_to_build_a_charging_station"]
#     CS_del  = (P["initial_charging_stations"] / tau_s) if tt < T0 + tau_s else CS_in  # steady-state delay

#     TTS     = lambda s: 148.556 * s - 292712
#     TTS_del = (P["initial_total_truck_fleet_size"] / tau_d) if tt < T0 + tau_d \
#               else TTS(tt - tau_d)

#     RDS = x[6] / P["time_to_spend_rd_funds"]

#     return [
#         val("PC", tt, x, u),
#         val("UF", tt, x, u),
#         val("CSUC", tt, x, u),
#         ES - ES_del,
#         CS_in - CS_del,
#         val("PPICS", tt, x, u),
#         val("RDF", tt, x, u),
#         RDS * P["technology_improvement_per_sek_spent"],
#         TTS(tt) - TTS_del,
#         val("APCS", tt, x, u),
#         val("PGICS", tt, x, u),
#         val("SS", tt, x, u),
#     ]


x0 = np.array([
    dropped_defaults["initial_purchase_cost_of_etrucks"],
    dropped_defaults["initial_utility_function"],
    dropped_defaults["initial_charging_stations_under_construction"],
    dropped_defaults["initial_etruck_fleet_size"],
    dropped_defaults["initial_charging_stations"],
    dropped_defaults["initial_potential_private_fund"],
    dropped_stock_defaults["_integ_rd_fund_of_etrucks"],
    dropped_stock_defaults["_integ_technology_maturity_of_etruck"],
    dropped_defaults["initial_total_truck_fleet_size"],
    dropped_defaults["initial_average_power_of_charging_station"],
    dropped_defaults["initial_potential_public_fund"],
    10.767
])
u  = [1, 1, 1, 1, 1, 1]             # values for inputs_list

# print(f"t = 2017.0625: {rhs_num(2017.0625, x0, u)}\n \
#         t = 2017.125: {rhs_num(2017.125, x0, u)}\n \
#         t = 2017.1875: {rhs_num(2017.1875, x0, u)}\n \
#         t = 2035: {rhs_num(2035.0, x0, u)}\n \
#         t = 2040: {rhs_num(2040.0, x0, u)}")

# model = pysd.read_vensim("C:/Users/tonoz/Desktop/KTH/TFM/Appendix1_Supplementary_material_Vensim_simulation_model.mdl") 
# model.initialize()
# doc = model.doc
# stocks = doc[doc["subtype" == "Integ"]]
# print([k for k in model.components if "integ" in str(k)])   # find the names

