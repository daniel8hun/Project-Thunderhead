"""Usage: make_crew_voice.py <unittags.blk> <out crew_voice.json>

The crew language of every ground vehicle, for Customization > Crew voice > "Auto" (19 Dec 2026).
The operator country decides (a Hungarian Leopard speaks Hungarian); a country the game has no voice for falls
back to the language of the vehicle's tech tree. Out: {vehicle id (lower case): language}; the languages are the
names the game uses in sound_studio.blk > languageToLocale."""
import json, re, sys

SRC, OUT = sys.argv[1:3]
TREE = {"ussr": "Russian", "germany": "German", "usa": "USA", "britain": "English", "japan": "Japanese",
        "china": "Chinese", "italy": "Italian", "france": "French", "sweden": "Swedish", "israel": "Hebrew"}
# operator countries: the game's own table (sound_studio.blk > operatorCountries), the main nations, and
# Portugal / Brazil (the game has a Portuguese crew but no line for them)
OPER = dict(TREE, russia="Russian", gdr="German", austria="German", switzerland="German", republic_china="Chinese",
            finland="Finnish", czech="Czech", south_africa="SouthAfrican", australia="Australian",
            hungary="Hungarian", poland="Polish", spain="Spanish", colombia="Spanish", venezuela="Spanish",
            turkey="Turkish", vietnam="Vietnamese", norway="Norwegian", india="Hindi", argentina="Argentine",
            lithuania="Lithuania", canada="USA", belgium="French", netherlands="Netherlands",
            thailand="Thailand", serbia="Serbian", indonesia="Indonesian", greece="Greek",
            portugal="Portuguese", brazil="Portuguese")


def lang(country, table):
    """country_hungary_modern -> Hungarian (the longest country name that fits wins)."""
    c = country[len("country_"):]
    for k in sorted(table, key=len, reverse=True):
        if c == k or c.startswith(k + "_"):
            return table[k]


out = {}
text = open(SRC, encoding="utf-8", errors="replace").read()
for m in re.finditer(r"(?ms)^(\w+)\{\n(.*?)^\}", text):
    body = m.group(2)
    if 'type:t="tank"' not in body:
        continue
    op = re.search(r'operatorCountry:t="(country_\w+)"', body)
    tree = re.search(r"tags\{[^}]*?(country_\w+):b=yes", body, re.S)
    v = (op and lang(op.group(1), OPER)) or (tree and lang(tree.group(1), TREE))
    if v:
        out[m.group(1).lower()] = v
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=0, sort_keys=True)
print(len(out), "ground vehicles")
