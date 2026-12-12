"""One-off helper used to write crops.json (kept for reviewers; the app reads crops.json).

Columns: id | category | shelf_life_days | seasons | agmarknet-style aliases | en | kn | hi | mr | te | ta | ml
Empty language cells mean "not yet reviewed" -> the UI falls back to English.
"""

import json
from pathlib import Path

ROWS = """
paddy|cereals|365|kharif,rabi|paddy,paddy(dhan)(common),paddy(dhan)(basmati),rice,dhan,paddy dhan|Rice / Paddy|ಭತ್ತ|धान|भात|వరి|நெல்|നെല്ല്
wheat|cereals|365|rabi|wheat,wheat atta|Wheat|ಗೋಧಿ|गेहूँ|गहू|గోధుమ|கோதுமை|ഗോതമ്പ്
maize|cereals|240|kharif,rabi|maize,makka,corn|Maize|ಮೆಕ್ಕೆಜೋಳ|मक्का|मका|మొక్కజొన్న|மக்காச்சோளம்|ചോളം
jowar|cereals|365|kharif,rabi|jowar,jowar(sorghum),sorghum,cholam|Jowar|ಜೋಳ|ज्वार|ज्वारी|జొన్న|சோளம்|മണിച്ചോളം
bajra|cereals|240|kharif|bajra,bajra(pearl millet/cumbu),pearl millet,cumbu|Bajra|ಸಜ್ಜೆ|बाजरा|बाजरी|సజ్జ|கம்பு|കമ്പ്
ragi|cereals|365|kharif|ragi,ragi (finger millet),finger millet,nachni|Ragi|ರಾಗಿ|रागी|नाचणी|రాగి|கேழ்வரகு|റാഗി
barley|cereals|365|rabi|barley,barley (jau),jau|Barley|ಬಾರ್ಲಿ|जौ|सातू|బార్లీ|வாற்கோதுமை|ബാർലി
foxtail_millet|cereals|365|kharif|foxtail millet,foxtail millet(navane),navane,kangni|Foxtail Millet|ನವಣೆ|कंगनी|राळा|కొర్ర|தினை|തിന
little_millet|cereals|365|kharif|little millet,samai,kutki|Little Millet|ಸಾಮೆ|कुटकी||సామ|சாமை|ചാമ
kodo_millet|cereals|365|kharif|kodo millet,kodo millet(varagu),varagu,kodo|Kodo Millet|ಹಾರಕ|कोदो|कोद्रा|అరికె|வரகு|വരക്
barnyard_millet|cereals|365|kharif|barnyard millet,sanwa,sawan|Barnyard Millet|ಊದಲು|सांवा||ఊదలు|குதிரைவாலி|
proso_millet|cereals|365|kharif|proso millet,cheena|Proso Millet|ಬರಗು|चीना||వరిగ|பனிவரகு|
tur|pulses|365|kharif|arhar (tur/red gram)(whole),arhar,tur,toor,red gram,arhar dal(tur dal),tur dal|Tur / Arhar|ತೊಗರಿ|अरहर|तूर|కంది|துவரை|തുവര
chana|pulses|365|rabi|bengal gram(gram)(whole),bengal gram,gram,chana,bengal gram dal (chana dal)|Bengal Gram / Chana|ಕಡಲೆ|चना|हरभरा|శనగ|கொண்டைக்கடலை|കടല
moong|pulses|365|kharif,zaid|green gram (moong)(whole),green gram,moong,green gram dal (moong dal)|Green Gram / Moong|ಹೆಸರು|मूंग|मूग|పెసర|பாசிப்பயறு|ചെറുപയർ
urad|pulses|365|kharif|black gram (urd beans)(whole),black gram,urad,urd,black gram dal (urd dal)|Black Gram / Urad|ಉದ್ದು|उड़द|उडीद|మినుము|உளுந்து|ഉഴുന്ന്
masoor|pulses|365|rabi|lentil (masur)(whole),lentil,masur,masoor,masur dal|Masoor|ಮಸೂರ್|मसूर|मसूर||மைசூர் பருப்பு|മസൂർ
field_pea|pulses|365|rabi|peas(dry),field pea,dry peas,matar|Field Pea|ಬಟಾಣಿ|मटर|वाटाणा|బఠాణీ|பட்டாணி|പട്ടാണി
cowpea|pulses|365|kharif|cowpea (lobia/karamani),cowpea(veg),cowpea,lobia,karamani|Cowpea|ಅಲಸಂದೆ|लोबिया|चवळी|బొబ్బర్లు|காராமணி|വൻപയർ
horse_gram|pulses|365|rabi|kulthi(horse gram),horse gram,kulthi,hurali|Horse Gram|ಹುರುಳಿ|कुलथी|कुळीथ|ఉలవలు|கொள்ளு|മുതിര
groundnut|oilseeds|180|kharif,rabi|groundnut,groundnut pods (raw),groundnut (split),peanut|Groundnut|ಶೇಂಗಾ|मूंगफली|भुईमूग|వేరుశనగ|நிலக்கடலை|നിലക്കടല
soybean|oilseeds|240|kharif|soyabean,soybean,soya bean|Soybean|ಸೋಯಾಬೀನ್|सोयाबीन|सोयाबीन|సోయాబీన్|சோயாபீன்ஸ்|സോയാബീൻ
mustard|oilseeds|365|rabi|mustard,sarson,rai,mustard seed|Mustard|ಸಾಸಿವೆ|सरसों|मोहरी|ఆవాలు|கடுகு|കടുക്
rapeseed|oilseeds|365|rabi|rapeseed,toria,rapeseed and mustard|Rapeseed||तोरिया||||
sunflower|oilseeds|180|kharif,rabi|sunflower,sunflower seed|Sunflower|ಸೂರ್ಯಕಾಂತಿ|सूरजमुखी|सूर्यफूल|పొద్దుతిరుగుడు|சூரியகாந்தி|സൂര്യകാന്തി
sesame|oilseeds|365|kharif|sesamum(sesame,gingelly,til),sesamum,sesame,gingelly,til|Sesame|ಎಳ್ಳು|तिल|तीळ|నువ్వులు|எள்|എള്ള്
castor|oilseeds|365|kharif|castor seed,castor|Castor|ಹರಳು|अरंडी|एरंडी|ఆముదం|ஆமணக்கு|ആവണക്ക്
linseed|oilseeds|365|rabi|linseed,alsi,flaxseed|Linseed|ಅಗಸೆ|अलसी|जवस|అవిసె|ஆளி விதை|ചെറുചണവിത്ത്
safflower|oilseeds|365|rabi|safflower,kardi|Safflower|ಕುಸುಬೆ|कुसुम|करडई|కుసుమ|குசும்பா|
niger_seed|oilseeds|365|kharif|niger seed (ramtil),niger seed,ramtil,niger|Niger Seed|ಗುರೆಳ್ಳು|रामतिल|कारळे|వెర్రి నువ్వులు|பேயெள்|
tomato|vegetables|7|year_round|tomato,tomatoes,tamatar,tomato hybrid,tomato local|Tomato|ಟೊಮೇಟೊ|टमाटर|टोमॅटो|టమాటా|தக்காளி|തക്കാളി
onion|vegetables|60|kharif,rabi|onion,onions,big onion,small onion,onion red,red onion,pyaz|Onion|ಈರುಳ್ಳಿ|प्याज़|कांदा|ఉల్లిపాయ|வெங்காயம்|ഉള്ളി
potato|vegetables|90|rabi|potato,aloo|Potato|ಆಲೂಗಡ್ಡೆ|आलू|बटाटा|బంగాళాదుంప|உருளைக்கிழங்கு|ഉരുളക്കിഴങ്ങ്
brinjal|vegetables|5|year_round|brinjal,baingan,eggplant|Brinjal|ಬದನೆಕಾಯಿ|बैंगन|वांगी|వంకాయ|கத்தரிக்காய்|വഴുതനങ്ങ
cabbage|vegetables|10|rabi|cabbage|Cabbage|ಎಲೆಕೋಸು|पत्ता गोभी|कोबी|క్యాబేజీ|முட்டைக்கோஸ்|കാബേജ്
cauliflower|vegetables|5|rabi|cauliflower|Cauliflower|ಹೂಕೋಸು|फूलगोभी|फ्लॉवर|కాలీఫ్లవర్|காலிஃபிளவர்|കോളിഫ്ലവർ
green_chilli|vegetables|7|year_round|green chilli,green chilly,chilly green|Green Chilli|ಹಸಿಮೆಣಸಿನಕಾಯಿ|हरी मिर्च|हिरवी मिरची|పచ్చిమిర్చి|பச்சை மிளகாய்|പച്ചമുളക്
capsicum|vegetables|7|year_round|capsicum,shimla mirch|Capsicum|ದಪ್ಪ ಮೆಣಸಿನಕಾಯಿ|शिमला मिर्च|ढोबळी मिरची|క్యాప్సికం|குடைமிளகாய்|കാപ്സിക്കം
okra|vegetables|4|kharif,zaid|bhindi(ladies finger),bhindi,ladies finger,okra|Okra|ಬೆಂಡೆಕಾಯಿ|भिंडी|भेंडी|బెండకాయ|வெண்டைக்காய்|വെണ്ടയ്ക്ക
cucumber|vegetables|5|zaid,kharif|cucumbar(kheera),cucumber,kheera|Cucumber|ಸೌತೆಕಾಯಿ|खीरा|काकडी|దోసకాయ|வெள்ளரிக்காய்|വെള്ളരിക്ക
bottle_gourd|vegetables|7|zaid,kharif|bottle gourd,lauki,ghiya|Bottle Gourd|ಸೋರೆಕಾಯಿ|लौकी|दुधी भोपळा|సొరకాయ|சுரைக்காய்|ചുരയ്ക്ക
bitter_gourd|vegetables|5|zaid,kharif|bitter gourd,karela|Bitter Gourd|ಹಾಗಲಕಾಯಿ|करेला|कारले|కాకరకాయ|பாகற்காய்|പാവയ്ക്ക
ridge_gourd|vegetables|5|zaid,kharif|ridgeguard(tori),ridge gourd,tori,turai|Ridge Gourd|ಹೀರೆಕಾಯಿ|तोरई|दोडका|బీరకాయ|பீர்க்கங்காய்|പീച്ചിങ്ങ
pumpkin|vegetables|60|zaid,kharif|pumpkin,kaddu|Pumpkin|ಕುಂಬಳಕಾಯಿ|कद्दू|लाल भोपळा|గుమ్మడికాయ|பூசணிக்காய்|മത്തങ്ങ
carrot|vegetables|14|rabi|carrot|Carrot|ಕ್ಯಾರೆಟ್|गाजर|गाजर|క్యారెట్|கேரட்|കാരറ്റ്
radish|vegetables|5|rabi|raddish,radish,mooli|Radish|ಮೂಲಂಗಿ|मूली|मुळा|ముల్లంగి|முள்ளங்கி|മുള്ളങ്കി
beans|vegetables|5|year_round|beans,french beans (frasbean),french beans|Beans|ಹುರುಳಿಕಾಯಿ|सेम|फरसबी|బీన్స్|பீன்ஸ்|ബീൻസ്
green_peas|vegetables|5|rabi|peas wet,green peas,peas cod,peas(green)|Peas (green)|ಹಸಿ ಬಟಾಣಿ|हरी मटर|हिरवा वाटाणा|పచ్చి బఠాణీ|பச்சை பட்டாணி|പച്ചപ്പട്ടാണി
drumstick|vegetables|5|year_round|drumstick,moringa|Drumstick|ನುಗ್ಗೆಕಾಯಿ|सहजन|शेवगा|మునగకాయ|முருங்கைக்காய்|മുരിങ്ങക്കായ
garlic|vegetables|120|rabi|garlic,lahsun|Garlic|ಬೆಳ್ಳುಳ್ಳಿ|लहसुन|लसूण|వెల్లుల్లి|பூண்டு|വെളുത്തുള്ളി
ginger|vegetables|30|kharif|ginger(green),ginger,adrak|Ginger|ಶುಂಠಿ|अदरक|आले|అల్లం|இஞ்சி|ഇഞ്ചി
beetroot|vegetables|14|rabi|beetroot,beet root|Beetroot|ಬೀಟ್‌ರೂಟ್|चुकंदर|बीट|బీట్‌రూట్|பீட்ரூட்|ബീറ്റ്റൂട്ട്
sweet_potato|vegetables|30|kharif,rabi|sweet potato,shakarkand|Sweet Potato|ಗೆಣಸು|शकरकंद|रताळे|చిలగడదుంప|சர்க்கரைவள்ளிக்கிழங்கு|മധുരക്കിഴങ്ങ്
tapioca|vegetables|5|year_round|tapioca,cassava|Tapioca|ಮರಗೆಣಸು|कसावा||కర్రపెండలం|மரவள்ளிக்கிழங்கு|കപ്പ
spinach|vegetables|2|rabi|spinach,palak|Spinach|ಪಾಲಕ್|पालक|पालक|పాలకూర|பசலைக்கீரை|പാലക്ക്
fenugreek_leaves|vegetables|2|rabi|methi(leaves),methi leaves,fenugreek leaves|Fenugreek Leaves|ಮೆಂತ್ಯ ಸೊಪ್ಪು|मेथी पत्ता|मेथीची भाजी|మెంతి కూర|வெந்தயக் கீரை|ഉലുവ ഇല
coriander_leaves|vegetables|2|year_round|coriander(leaves),coriander leaves,green coriander|Coriander Leaves|ಕೊತ್ತಂಬರಿ ಸೊಪ್ಪು|हरा धनिया|कोथिंबीर|కొత్తిమీర|கொத்தமல்லி இலை|മല്ലിയില
mint|vegetables|2|year_round|mint(pudina),mint,pudina|Mint|ಪುದೀನ|पुदीना|पुदिना|పుదీనా|புதினா|പുതിന
amaranthus|vegetables|2|year_round|amaranthus,chaulai|Amaranthus|ದಂಟಿನ ಸೊಪ್ಪು|चौलाई|माठ|తోటకూర|முளைக்கீரை|ചീര
cluster_beans|vegetables|5|kharif|cluster beans,gawar|Cluster Beans|ಗೋರಿಕಾಯಿ|ग्वार फली|गवार|గోరుచిక్కుడు|கொத்தவரங்காய்|കൊത്തമര
ash_gourd|vegetables|30|kharif|ashgourd,ash gourd,petha|Ash Gourd|ಬೂದುಕುಂಬಳಕಾಯಿ|पेठा|कोहळा|బూడిద గుమ్మడి|சாம்பல் பூசணி|കുമ്പളങ്ങ
snake_gourd|vegetables|5|kharif|snakeguard,snake gourd|Snake Gourd|ಪಡವಲಕಾಯಿ|चिचिंडा|पडवळ|పొట్లకాయ|புடலங்காய்|പടവലങ്ങ
ivy_gourd|vegetables|5|year_round|little gourd (kundru),little gourd,kundru,tondli,ivy gourd,thondekai,tondekai|Ivy Gourd|ತೊಂಡೆಕಾಯಿ|कुंदरू|तोंडली|దొండకాయ|கோவைக்காய்|കോവയ്ക്ക
pointed_gourd|vegetables|5|kharif|pointed gourd (parval),pointed gourd,parval,parwal|Pointed Gourd||परवल|परवर|||
sponge_gourd|vegetables|5|kharif|sponge gourd,nenua|Sponge Gourd||नेनुआ|घोसाळे|||
tinda|vegetables|5|zaid|tinda,round gourd|Tinda||टिंडा|ढेमसे|||
colocasia|vegetables|30|kharif|colacasia,colocasia,arvi,taro|Colocasia|ಕೆಸುವಿನ ಗಡ್ಡೆ|अरबी|अळू|చామదుంప|சேப்பங்கிழங்கு|ചേമ്പ്
elephant_yam|vegetables|60|kharif|elephant yam (suran),elephant yam,suran,amphophalus,amorphophallus|Elephant Yam|ಸುವರ್ಣಗಡ್ಡೆ|जिमीकंद|सुरण|కంద|சேனைக்கிழங்கு|ചേന
knol_khol|vegetables|7|rabi|knool khol,knol khol,kohlrabi|Knol Khol|ನವಿಲುಕೋಸು|गांठ गोभी|नवलकोल|నూల్ కోల్|நூல்கோல்|
mushroom|vegetables|3|year_round|mushrooms,mushroom,mashrooms|Mushroom|ಅಣಬೆ|मशरूम|मशरूम|పుట్టగొడుగులు|காளான்|കൂൺ
mango|fruits|7|zaid|mango,mango (raw-ripe),mango(raw)|Mango|ಮಾವು|आम|आंबा|మామిడి|மாம்பழம்|മാങ്ങ
banana|fruits|7|year_round|banana,banana - green,banana(green)|Banana|ಬಾಳೆಹಣ್ಣು|केला|केळी|అరటి|வாழைப்பழம்|വാഴപ്പഴം
grapes|fruits|7|rabi|grapes|Grapes|ದ್ರಾಕ್ಷಿ|अंगूर|द्राक्षे|ద్రాక్ష|திராட்சை|മുന്തിരി
apple|fruits|60|kharif|apple|Apple|ಸೇಬು|सेब|सफरचंद|ఆపిల్|ஆப்பிள்|ആപ്പിൾ
orange|fruits|21|rabi|orange,santra|Orange|ಕಿತ್ತಳೆ|संतरा|संत्री|నారింజ|ஆரஞ்சு|ഓറഞ്ച്
pomegranate|fruits|30|year_round|pomegranate,anar|Pomegranate|ದಾಳಿಂಬೆ|अनार|डाळिंब|దానిమ్మ|மாதுளை|മാതളനാരങ്ങ
papaya|fruits|5|year_round|papaya,papaya (raw)|Papaya|ಪರಂಗಿ|पपीता|पपई|బొప్పాయి|பப்பாளி|പപ്പായ
guava|fruits|5|rabi|guava|Guava|ಸೀಬೆ|अमरूद|पेरू|జామ|கொய்யா|പേരയ്ക്ക
watermelon|fruits|14|zaid|water melon,watermelon|Watermelon|ಕಲ್ಲಂಗಡಿ|तरबूज|कलिंगड|పుచ్చకాయ|தர்பூசணி|തണ്ണിമത്തൻ
muskmelon|fruits|7|zaid|karbuja(musk melon),musk melon,muskmelon,kharbuja|Muskmelon|ಕರಬೂಜ|खरबूजा|खरबूज|కర్బూజ|முலாம்பழம்|ഷമാം
pineapple|fruits|7|year_round|pineapple|Pineapple|ಅನಾನಸ್|अनानास|अननस|అనాస|அன்னாசி|കൈതച്ചക്ക
sapota|fruits|5|year_round|chikoos(sapota),sapota,chikoo|Sapota|ಸಪೋಟ|चीकू|चिक्कू|సపోటా|சப்போட்டா|സപ്പോട്ട
lemon|fruits|14|year_round|lemon,lime|Lemon|ನಿಂಬೆಹಣ್ಣು|नींबू|लिंबू|నిమ్మకాయ|எலுமிச்சை|ചെറുനാരങ്ങ
sweet_lime|fruits|21|year_round|mousambi(sweet lime),mousambi,sweet lime,mosambi|Sweet Lime|ಮೂಸಂಬಿ|मौसमी|मोसंबी|బత్తాయి|சாத்துக்குடி|മുസംബി
coconut|fruits|60|year_round|coconut,coconut seed|Coconut|ತೆಂಗಿನಕಾಯಿ|नारियल|नारळ|కొబ్బరి|தேங்காய்|തേങ്ങ
jackfruit|fruits|5|zaid|jack fruit,jackfruit|Jackfruit|ಹಲಸು|कटहल|फणस|పనస|பலாப்பழம்|ചക്ക
litchi|fruits|3|zaid|litchi,lichi|Litchi|ಲಿಚಿ|लीची|लिची|లిచీ|லிச்சி|ലിച്ചി
strawberry|fruits|3|rabi|strawberry|Strawberry|ಸ್ಟ್ರಾಬೆರಿ|स्ट्रॉबेरी|स्ट्रॉबेरी|స్ట్రాబెర్రీ|ஸ்ட்ராபெர்ரி|സ്ട്രോബെറി
custard_apple|fruits|4|kharif|custard apple (sharifa),custard apple,sitaphal,sharifa|Custard Apple|ಸೀತಾಫಲ|शरीफा|सीताफळ|సీతాఫలం|சீத்தாப்பழம்|ആത്തച്ചക്ക
pear|fruits|14|kharif|pear(marasebu),pear,nashpati|Pear|ಮರಸೇಬು|नाशपाती|नासपती|బేరి|பேரிக்காய்|സബർജല്ലി
plum|fruits|7|zaid|plum,aloo bukhara|Plum||आलूबुखारा|आलुबुखार|||
amla|fruits|10|rabi|amla(nelli kai),amla,nelli kai,indian gooseberry|Amla|ನೆಲ್ಲಿಕಾಯಿ|आंवला|आवळा|ఉసిరి|நெல்லிக்காய்|നെല്ലിക്ക
ber|fruits|7|rabi|ber(zizyphus/borehannu),ber,jujube,borehannu|Ber|ಬೋರೆಹಣ್ಣು|बेर|बोर|రేగు|இலந்தைப்பழம்|ഇലന്തപ്പഴം
kinnow|fruits|21|rabi|kinnow|Kinnow||किन्नू|किन्नो|||
turmeric|spices|365|kharif|turmeric,turmeric (raw),haldi|Turmeric|ಅರಿಶಿನ|हल्दी|हळद|పసుపు|மஞ்சள்|മഞ്ഞൾ
red_chilli|spices|365|kharif,rabi|dry chillies,red chilli,dry chilli,chilli red,chili red|Red Chilli (dry)|ಒಣ ಮೆಣಸಿನಕಾಯಿ|लाल मिर्च|लाल मिरची|ఎండు మిర్చి|காய்ந்த மிளகாய்|ഉണക്കമുളക്
black_pepper|spices|365|perennial|black pepper,pepper garbled,pepper ungarbled,pepper|Black Pepper|ಕಾಳುಮೆಣಸು|काली मिर्च|काळी मिरी|మిరియాలు|மிளகு|കുരുമുളക്
cardamom|spices|365|perennial|cardamoms,cardamom,elaichi|Cardamom|ಏಲಕ್ಕಿ|इलायची|वेलची|యాలకులు|ஏலக்காய்|ഏലം
coriander|spices|365|rabi|corriander seed,coriander seed,coriander,dhaniya|Coriander (seed)|ಕೊತ್ತಂಬರಿ ಬೀಜ|धनिया|धणे|ధనియాలు|கொத்தமல்லி விதை|മല്ലി
cumin|spices|365|rabi|cummin seed(jeera),cumin seed,cumin,jeera|Cumin|ಜೀರಿಗೆ|जीरा|जिरे|జీలకర్ర|சீரகம்|ജീരകം
fennel|spices|365|rabi|fennel,soanf,saunf,fennel seed|Fennel|ಸೋಂಪು|सौंफ|बडीशेप|సోంపు|சோம்பு|പെരുഞ്ചീരകം
fenugreek|spices|365|rabi|methi seeds,fenugreek seed,fenugreek,methi|Fenugreek|ಮೆಂತ್ಯ|मेथी|मेथी|మెంతులు|வெந்தயம்|ഉലുവ
clove|spices|365|perennial|cloves,clove,laung|Clove|ಲವಂಗ|लौंग|लवंग|లవంగం|கிராம்பு|ഗ്രാമ്പൂ
nutmeg|spices|365|perennial|nutmeg,jaiphal|Nutmeg|ಜಾಯಿಕಾಯಿ|जायफल|जायफळ|జాజికాయ|ஜாதிக்காய்|ജാതിക്ക
tamarind|spices|365|rabi|tamarind fruit,tamarind,imli|Tamarind|ಹುಣಸೆಹಣ್ಣು|इमली|चिंच|చింతపండు|புளி|പുളി
cotton|commercial|365|kharif|cotton,kapas,cotton seed|Cotton|ಹತ್ತಿ|कपास|कापूस|పత్తి|பருத்தி|പരുത്തി
sugarcane|commercial|3|perennial|sugarcane,ganna|Sugarcane|ಕಬ್ಬು|गन्ना|ऊस|చెరకు|கரும்பு|കരിമ്പ്
tobacco|commercial|365|rabi|tobacco|Tobacco|ತಂಬಾಕು|तंबाकू|तंबाखू|పొగాకు|புகையிலை|പുകയില
tea|commercial|365|perennial|tea|Tea|ಚಹಾ|चाय|चहा|తేయాకు|தேயிலை|തേയില
coffee|commercial|365|perennial|coffee|Coffee|ಕಾಫಿ|कॉफ़ी|कॉफी|కాఫీ|காபி|കാപ്പി
arecanut|commercial|365|perennial|arecanut(betelnut/supari),arecanut,betelnut,supari|Arecanut|ಅಡಿಕೆ|सुपारी|सुपारी|వక్క|பாக்கு|അടയ്ക്ക
jute|commercial|365|kharif|jute,patsan|Jute|ಸೆಣಬು|पटसन|ताग|జనపనార|சணல்|ചണം
rubber|commercial|365|perennial|rubber|Rubber|ರಬ್ಬರ್|रबड़|रबर|రబ్బరు|ரப்பர்|റബ്ബർ
cashew|commercial|365|zaid|cashewnuts,cashew nut,cashew,kaju|Cashew|ಗೋಡಂಬಿ|काजू|काजू|జీడిపప్పు|முந்திரி|കശുവണ്ടി
betel_leaves|commercial|5|year_round|betal leaves,betel leaves,paan|Betel Leaves|ವೀಳ್ಯದೆಲೆ|पान|विड्याची पाने|తమలపాకు|வெற்றிலை|വെറ്റില
guar_seed|commercial|365|kharif|guar seed(cluster beans seed),guar seed,guar,guar gum|Guar Seed||ग्वार बीज|गवार बी|||
"""
LANGS = ("en", "kn", "hi", "mr", "te", "ta", "ml")
crops = []
for line in ROWS.strip().splitlines():
    p = line.split("|")
    assert len(p) == 12, line
    cid, cat, shelf, seasons, aliases = p[:5]
    names = {lang: v.strip() for lang, v in zip(LANGS, p[5:], strict=True) if v.strip()}
    crops.append(
        {
            "id": cid,
            "category": cat,
            "shelf_life_days": int(shelf),
            "seasons": seasons.split(","),
            "aliases": [a.strip() for a in aliases.split(",") if a.strip()],
            "names": names,
            "price_unit": "quintal",
        }
    )
assert len({c["id"] for c in crops}) == len(crops)
out = {
    "_note": "Crop master seed. Regional names reviewed for common usage; empty languages fall back to English. "
    "Varieties are not listed here: they come from official market records. Edit the 'crops' table to add crops.",
    "categories": ["cereals", "pulses", "oilseeds", "vegetables", "fruits", "spices", "commercial"],
    "crops": crops,
}
Path(__file__).with_name("crops.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
)
print(len(crops), "crops")
