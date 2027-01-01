"""Where each Landsat photo was taken, from NASA's "Your Name in Landsat"."""
TABLE = """
0_0 0_1|Lake Waccamaw, North Carolina, USA|34 17 16.7 N 78 30 44.3 W
1_0 i_2|Conesus Lake, New York, USA|42 47 11.0 N 77 42 58.1 W
2_0 2_1|Pennsylvania Hills, USA|40 21 59.6 N 78 21 23.7 W
2_2 2_3|Great Fish River Nature Reserve, South Africa|33 03 56.6 S 26 49 52.9 E
3_0 3_1|Lake Massinger, Mozambique|23 53 13.6 S 32 02 54.7 E
3_2 3_3|Province of Sondrio, Italy|46 17 38.3 N 9 25 14.5 E
4_0 4_1|Lac Assinica, Quebec, Canada|50 24 34.1 N 74 57 48.0 W
5_0 5_1|Yukon, Canada|66 20 25.7 N 134 21 01.7 W
6_0 6_1 g_3 g_4|Amazon River, Peru|4 11 25.7 S 73 19 36.9 W
7_0 l_2|Regina, Saskatchewan, Canada|50 11 51.7 N 104 17 15.4 W
7_1 l_3|Regina, Saskatchewan, Canada|50 12 41.3 N 104 43 38.1 W
8_0 8_1 8_2|Hudson Bay, Ontario, Canada|55 52 34.3 N 87 52 27.5 W
9_0 b_0|Holla Bend, Arkansas, USA|35 08 41.1 N 93 03 16.5 W
a_0 a_1|Hickman, Kentucky, USA|36 35 20.8 N 89 20 26.9 W
a_2|Farm Island, Maine, USA|45 43 43.8 N 69 46 08.9 W
a_3|Lake Guakhmaz, Azerbaijan|40 39 50.8 N 47 06 36.2 E
a_4|Yukon Delta, Alaska, USA|62 33 17.7 N 164 56 10.3 W
a_5|Lake Mjøsa, Norway|60 45 52.7 N 10 56 43.2 E
a_6 a_7 a_8|Amazon River, Peru|4 36 00.9 S 74 27 33.3 W
b_1|Madeira River, Brazil|7 37 00.1 S 62 55 17.0 W
c_0|Black Rock Desert, Nevada, USA|40 47 15.8 N 119 12 13.0 W
c_1|Deception Island, Antarctica|62 57 22.3 S 60 38 32.8 W
c_2|False River, Louisiana, USA|30 38 39.7 N 91 26 45.7 W
d_0|Akimiski Island, Canada|53 00 58.5 N 81 18 24.6 W
d_1|Lake Tandou, Australia|32 37 17.8 S 142 04 21.4 E
e_0|Firn-filled Fjords, Tibet|29 15 46.9 N 96 19 03.8 E
e_1|Sea of Okhotsk, Russia|54 42 50.3 N 136 34 20.4 E
e_2|Bellona Plateau, Coral Sea|20 30 00.0 S 158 30 00.0 E
e_3|Breiðamerkurjökull glacier, Iceland|64 05 45.0 N 16 21 45.6 W
f_0|Mato Grosso, Brazil|13 50 26.9 S 55 17 55.0 W
f_1 f_2|Woodstock Dam, South Africa|28 44 01.3 S 29 12 30.1 E
g_0 g_1|Fonte Boa, Amazonas, Brazil|2 26 30.8 S 66 16 43.7 W
g_2|Denmark Strait, Greenland|68 29 27.4 N 25 41 59.9 W
g_5 g_6 g_7|Amazon River, Brazil|2 38 48.2 S 67 08 42.3 W
h_0|Southwestern Kyrgyzstan|40 14 03.6 N 71 14 22.8 E
h_1|Khorinsky District, Russia|52 02 50.4 N 109 46 51.2 E
h_2|Brunswick, Maryland, USA|39 19 00.0 N 77 36 31.2 W
i_0 i_1|Borgarbyggð, Iceland|64 45 46.4 N 22 27 28.0 W
i_3|Etosha National Park, Namibia|18 29 15.2 S 16 10 14.6 E
i_4|Djebel Ouarkziz, Morocco|28 18 01.5 N 10 33 58.5 W
i_5|Holuhraun Lava Field, Iceland|64 51 11.2 N 16 49 37.2 W
j_0|Great Barrier Reef, Australia|18 20 55.3 S 146 50 51.4 E
j_1|Karakaya Dam, Turkey|38 29 37.7 N 38 26 39.5 E
j_2|Lake Superior, USA|46 41 10.2 N 90 23 11.5 W
k_0|Sirmilik National Park, Canada|72 05 01.1 N 76 48 42.9 W
k_1|Golmud, China|35 36 46.3 N 95 03 45.9 E
l_0|Nusantara, Indonesia|0 58 18.1 S 116 41 58.9 E
l_1|Xinjiang, China|40 04 02.8 N 77 40 00.7 E
m_0 m_1 m_2|Shenandoah River, Virginia, USA|38 46 32.2 N 78 24 07.1 W
m_3 m_4|Paw Paw Bends, Potomac River, USA|39 35 37.9 N 78 25 24.0 W
m_5|Tian Shan Mountains, Kyrgyzstan|42 07 16.4 N 80 02 44.1 E
n_0 n_1|Yapacani, Bolivia|17 18 29.7 S 63 53 19.0 W
n_2|São Miguel do Araguaia, Brazil|12 56 44.3 S 50 29 42.0 W
o_0|Crater Lake, Oregon, USA|42 56 10.0 N 122 06 04.7 W
o_1|Manicouagan Reservoir, Canada|51 22 42.4 N 68 40 27.2 W
p_0|Mackenzie River Delta, Canada|68 12 54.4 N 134 23 15.3 W
p_1|Riberalta, Bolivia|10 52 44.0 S 66 02 52.0 W
q_0|Lonar Crater, India|19 58 36.8 N 76 30 30.6 E
q_1|Mount Tambora, Indonesia|8 14 31.3 S 117 59 31.2 E
r_0|Lago Menendez, Argentina|42 41 14.9 S 71 52 21.7 W
r_1|Florida Keys, USA|24 45 30.4 N 81 31 53.6 W
r_2|Canyonlands National Park, Utah, USA|38 26 27.8 N 109 45 03.3 W
s_0|Mackenzie River, Canada|68 25 01.0 N 134 08 35.2 W
s_1|Logone River, Cameroon|12 00 27.7 N 15 03 46.2 E
s_2|Rio Chapare, Bolivia|16 56 04.7 S 65 13 44.2 W
s_3 s_4|Araguaia River, Brazil|13 01 27.8 S 50 35 00.9 W
t_0|Liwa, United Arab Emirates|23 10 30.0 N 53 47 52.8 E
t_1|Lena River Delta, Russia|72 52 40.3 N 129 31 51.5 E
u_0|Canyonlands National Park, Utah, USA|38 16 09.1 N 109 55 32.7 W
u_1 u_2|Bamforth National Wildlife Refuge, Wyoming, USA|41 19 26.0 N 105 46 13.9 W
u_3 u_4|Southern Coast of Greenland|62 38 51.6 N 42 14 45.6 W
v_0|Cellina and Meduna Rivers, Italy|46 06 41.4 N 12 45 26.6 E
v_1|New South Wales, Australia|34 17 11.2 S 150 49 32.4 E
v_2|Mapleton, Maine, USA|46 32 40.5 N 68 15 06.4 W
w_0 w_1|Ponoy River, Russia|67 02 10.9 N 40 20 19.3 E
w_2|La Primavera, Colombia|5 26 57.9 N 69 47 57.0 W
w_3|Bogda Mountains, China|43 12 33.5 N 90 05 01.5 E
x_0|Wolstenholme Fjord, Greenland|76 44 03.8 N 68 36 23.3 W
x_1|Davis Strait, Greenland|62 14 14.8 N 49 34 49.9 W
x_2|Sermersooq Municipality, Greenland|66 37 05.2 N 36 22 05.9 W
y_0|Bíobío River, Chile|37 16 02.4 S 72 43 42.9 W
y_1|Estuario de Virrila, Peru|5 51 53.4 S 80 43 51.6 W
y_2|Tasman Glacier, New Zealand|43 31 19.4 S 170 49 53.7 E
z_0|Primavera do Leste, Brazil|15 29 38.9 S 54 20 27.5 W
z_1|Mohammed Boudiaf, Algeria|34 59 19.3 N 4 23 20.8 E
"""


def _degrees(d, m, s, side):
    return round((int(d) + int(m) / 60 + float(s) / 3600) * (-1 if side in "SW" else 1), 5)


PLACES = {}  # "a_5" -> (name, latitude, longitude)
for _row in TABLE.strip().splitlines():
    _ids, _name, _at = _row.split("|")
    _p = _at.split()
    for _i in _ids.split():
        PLACES[_i] = (_name, _degrees(*_p[:4]), _degrees(*_p[4:]))


def map_url(tile):
    _, lat, lon = PLACES[tile]
    return f"https://www.google.com/maps/@?api=1&map_action=map&center={lat},{lon}&zoom=11&basemap=satellite"
