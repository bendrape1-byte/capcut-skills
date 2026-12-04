"""Pull the structures each scene needs out of Z-Anatomy's Startup.blend into small files in ~/.claude/anatomy:
evaluated meshes with the world transform baked in (objects at the origin), material slots kept by name.
    blender -b ~/.claude/anatomy/za/Z-Anatomy/Startup.blend --python extract.py"""
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from look import DATA
os.makedirs(DATA, exist_ok=True)
FOOT = ["Talus.r","Calcaneus.r","Navicular bone.r","Cuboid bone.r","Medial cuneiform bone.r","Intermediate cuneiform bone.r",
        "Lateral cuneiform bone.r","First metatarsal bone.r","Second metatarsal bone.r","Third metatarsal bone.r",
        "Fourth metatarsal bone.r","Fifth metatarsal bone.r"] + [f"{p} phalanx of {n} finger of foot.r" for p in ("Proximal","Middle","Distal")
        for n in ("first","second","third","fourth","fifth")]
KNEE = ["Femur.r","Tibia.r","Fibula.r","Patella.r","Anterior cruciate ligament.r","Posterior cruciate ligament.r",
        "Lateral meniscus.r","Medial meniscus.r","Fibular collateral ligament.r","Superficial part of tibial collateral ligament.r",
        "Deep part of tibial collateral ligament.r","Anterior ligament of fibular head.r","Transverse ligament of knee",
        "Transverse ligament of knee.r","Popliteofibular ligament.r","Anterior meniscofemoral ligament.r","Posterior meniscofemoral ligament.r"]
ANKLE = ["Tibia.r","Fibula.r"] + FOOT + ["Anterior talofibular ligament.r","Calcaneofibular ligament.r","Posterior talofibular ligament.r",
         "Anterior tibiofibular ligament.r","Posterior tibiofibular ligament.r","Calcaneal tendon.r","Interosseous talocalcaneal ligament.r",
         "Lateral talocalcaneal ligament.r","Dorsal talonavicular ligament.r","Bifurcate ligament.r","Inferior fibular retinaculum.r",
         "Superior fibular retinaculum.r"]
MUSC = ["Gluteus maximus muscle.r","Gluteus medius muscle.r","Tensor fasciae latae.r","Iliotibial tract.r","Sartorius muscle.r",
        "Rectus femoris muscle.r","Vastus lateralis muscle.r","Vastus medialis muscle.r","Vastus intermedius muscle.r",
        "Adductor longus.r","Adductor magnus.r","Gracilis muscle.r","Pectineus muscle.r","Long head of biceps femoris.r",
        "Short head of biceps femoris.r","Semitendinosus muscle.r","Semimembranosus muscle.r","Lateral head of gastrocnemius.r",
        "Medial head of gastrocnemius.r","Soleus muscle.r","Tibialis anterior muscle.r","Extensor digitorum longus.r",
        "Extensor hallucis longus.r","Fibularis longus muscle.r","Fibularis brevis muscle.r","Calcaneal tendon.r","Popliteus muscle.r",
        "Plantaris muscle.r","Iliacus muscle.r","Psoas major.r"]
ART = ["External iliac artery.r","Femoral artery.r","Deep femoral artery.r","Popliteal artery.r","Anterior tibial artery.r",
       "Posterior tibial artery.r","Fibular artery.r","Dorsalis pedis artery.r","Lateral circumflex femoral artery.r",
       "Medial circumflex femoral artery.r","Descending genicular artery.r","Superior lateral genicular artery.r",
       "Superior medial genicular artery.r","Inferior lateral genicular artery.r","Inferior medial genicular artery.r"]
LEG = ["Hip bone.r","Femur.r","Tibia.r","Fibula.r","Patella.r"] + FOOT + KNEE[4:] + MUSC + ART
SETS = {"knee": KNEE, "ankle": ANKLE, "leg": LEG}
dg = bpy.context.evaluated_depsgraph_get()
for name, wanted in SETS.items():
    out = set()
    for n in wanted:
        o = bpy.data.objects.get(n)
        if o is None or o.type not in ("MESH", "CURVE"):
            print("SKIP", name, n); continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        me.name = n
        ob = bpy.data.objects.new(n + "#x", me)
        out.add(ob)
    bpy.data.libraries.write(f"{DATA}/za_{name}.blend", out, fake_user=True)
    print("WROTE", name, len(out))
