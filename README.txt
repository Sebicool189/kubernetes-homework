Hibatűrés és az alkalmazás helyreállása (BHS9W8)

1. A Deployment szerepe:
Deklaratívan kezeli az alkalmazás podjainak kívánt állapotát, elvégzi a rolling update-eket (fokozatos frissítés), és lehetővé teszi a visszaállítást (rollback).

2. A ReplicaSet szerepe:
Biztosítja, hogy a megadott számú, azonos pod mindig fusson. Ha kevesebb fut, újat indít, ha több, leállítja a fölöslegeset.

3. A Service szerepe:
Stabil virtuális IP-címet és DNS-nevet biztosít, és elosztja a forgalmat az egészséges (Ready állapotú) backend podok között.

4. Miért nem töri el tartósan az alkalmazást egy pod törlése:
Amikor egy podot törlünk, a ReplicaSet azonnal észleli, hogy a tényleges darabszám a kívánt alá csökkent, és új, helyettesítő podot indít. Közben a Service a forgalmat csak a Ready állapotú podokhoz irányítja, ezért az alkalmazás elérhető marad.

5. Mi történik a HPA replikaszámával, ha egy Python podot törlünk:
A HPA által kívánt replikaszám nem változik. A ReplicaSet egyszerűen új podot ütemez, hogy a HPA által beállított darabszám fennmaradjon.
