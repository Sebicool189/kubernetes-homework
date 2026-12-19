# Többkomponensű felhőnatív alkalmazás (BHS9W8)

## 1. Az alkalmazás áttekintése

Ez a projekt egy konténerizált, kétrétegű webalkalmazást valósít meg, amely Kubernetesen fut a `bhs9w8` névtérben:

- **Nginx frontend:** egy statikus HTML felületet szolgál ki, és fordított proxyként továbbítja az `/api/*` és `/health` kéréseket a Python backendnek a Kubernetes Service DNS-nevén keresztül.
- **Python backend:** egy Flask HTTP API, amely a következő végpontokat nyújtja: `/api/message`, `/api/info`, `/api/compute` (processzorigényes prímszámítás) és `/health`.
- **Python load generator (terheléskeltő):** pontosan ugyanazt a Docker image-et használja, mint a backend, de `load-generator` módban fut (`APP_MODE=load-generator`). Állítható számú, párhuzamos kérést küld közvetlenül a Python backend Service-nek.

## 2. Architektúra

```text
Böngésző / HTTP kliens
        |
        v (NodePort 30080)
+-----------------------+
|  Nginx Frontend       |  (Deployment: 1 replika, ConfigMap)
+-----------------------+
        |
        v (HTTP a ClusterIP Service-en keresztül: http://python-backend:5050)
+-----------------------+      +-------------------------+
|  Python Backend       | <--- |  Python Load Generator  |
|  (Deployment: 2-5,    |      |  (Deployment: 1 replika,|
|   HPA CPU cél: 50%)   |      |   ConfigMap-vezérelt)   |
+-----------------------+      +-------------------------+
```

## 3. Docker image készítése

Egyetlen Docker image támogatja mindkét módot (`server` és `load-generator`) az `APP_MODE` környezeti változó segítségével:

```bash
docker build -t python-homework:1.0 ./python-app
docker build -t python-homework:2.0 ./python-app
```

A `2.0` verzió a rolling update kísérlethez készült (módosított `/api/message` üzenettel). A chart és a kiinduló manifestek a `1.0` image-et használják.

Az image helyben épül (`imagePullPolicy: IfNotPresent`). Kind klaszter esetén előbb be kell tölteni: `kind load docker-image python-homework:1.0`.

## 4. Kubernetes telepítés

Kezdeti telepítés nyers Kubernetes manifestekkel:

```bash
kubectl create namespace bhs9w8
kubectl apply -f k8s/
kubectl get all -n bhs9w8
```

## 5. Terhelésgenerálás

A load generator a `load-generator-config` ConfigMapen keresztül konfigurálható:

- `BACKEND_URL`: `http://python-backend:5050`
- `REQUEST_INTERVAL`: a kéréskötegek közötti várakozás (másodperc)
- `COMPUTE_DURATION`: az egyes `/api/compute` hívások időtartama (másodperc)
- `CONCURRENT_REQUESTS`: a párhuzamos kérések száma egy kötegben

A ConfigMap módosítása után a Deployment újraindítása szükséges (a ConfigMapből származó környezeti változók nem frissülnek egy futó konténerben):

```bash
kubectl rollout restart deployment/python-load-generator -n bhs9w8
```

A Helm chartban ez automatikus: a load generator Deployment pod sablonjában lévő `checksum/config` annotáció miatt a ConfigMap változása új podot indít `helm upgrade`-kor.

## 6. Erőforrás-kezelés

Minden Deployment CPU- és memória-requestet és -limitet definiál:

- **Python Backend:** request `100m` CPU / `128Mi` RAM, limit `500m` CPU / `256Mi` RAM
- **Nginx Frontend:** request `50m` CPU / `64Mi` RAM, limit `250m` CPU / `128Mi` RAM
- **Load Generator:** request `50m` CPU / `64Mi` RAM, limit `200m` CPU / `128Mi` RAM

**Kulcsfogalmak:**

1. **CPU request és limit:** a request a podhoz garantáltan lefoglalt minimális CPU-mennyiség (ez alapján ütemezi a Kubernetes), a limit pedig az a felső korlát, amelyet a konténer nem léphet túl.
2. **A CPU-limit túllépése:** a Linux kernel (CFS) visszafogja (throttling) a konténert. A futás lassul, de a konténer nem áll le.
3. **A memórialimit túllépése:** a kernel `OOMKilled` (Out of Memory) hibával leállítja a konténert, és a Kubernetes újraindítja.
4. **Miért fontos a CPU request a HPA-nak:** a HPA a CPU-kihasználtságot a konténer CPU requestjének százalékában számolja (`tényleges használat / request * 100%`). Request nélkül a HPA nem tud százalékos kihasználtságot számítani.
5. **Legnagyobb CPU-fogyasztó:** nagy terhelés alatt a `python-backend` podok fogyasztják a legtöbb CPU-t, mert ők végzik a prímszámítást.

## 7. Horizontális pod-autoskálázás (HPA)

A `python-hpa` (`autoscaling/v2`) a `Deployment/python-backend`-et célozza `minReplicas: 2`, `maxReplicas: 5` és `averageUtilization: 50%` beállítással.

Ha a CPU-használat meghaladja a `100m` request 50%-át (podonként átlagosan `50m`), a HPA legfeljebb 5 replikáig növeli a podok számát. A terhelés csökkenése után a HPA kivárja a stabilizációs ablakot (~5 perc), majd visszaskáláz 2 replikára.

## 8. Hibatűrés

- **Deployment:** deklaratívan kezeli az alkalmazás kívánt állapotát, a rolling update-et és a visszaállítást (rollback).
- **ReplicaSet:** biztosítja, hogy a megadott számú azonos pod fusson egyszerre.
- **Service:** stabil virtuális IP-címet és DNS-nevet ad, és elosztja a forgalmat az egészséges podok között.
- **Pod törlése utáni helyreállás:** egy pod törlése nem töri el tartósan az alkalmazást, mert a ReplicaSet azonnal észleli az eltérést a kívánt és a tényleges darabszám között, és új podot indít, a Service pedig csak a `Ready` állapotú podokhoz irányít forgalmat.
- **A HPA viselkedése törléskor:** a HPA által kívánt replikaszám nem változik, a ReplicaSet egyszerűen pótolja a törölt podot.

## 9. Helm telepítés

A teljes stack telepítése vagy frissítése egyetlen paranccsal:

```bash
./deploy.sh
```

Kézi Helm parancsok:

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace bhs9w8
helm upgrade --install webapp ./helm/webapp --namespace bhs9w8 --create-namespace
helm list -n bhs9w8
helm status webapp -n bhs9w8
helm uninstall webapp -n bhs9w8
```

A `helm uninstall` a chart által kezelt összes Kubernetes erőforrást eltávolítja (Deploymentek, Service-ek, ConfigMapek, HPA), a `bhs9w8` névtér viszont megmarad.

A `values.yaml` fontosabb beállításai (a teljes lista a fájlban található): Python image és replikaszám, erőforrás-requestek és -limitek, HPA (`hpa.enabled`, `minReplicas`, `maxReplicas`, `targetCPUUtilizationPercentage`), Nginx NodePort, valamint a load generator paraméterei (`requestInterval`, `computeDuration`, `concurrentRequests`).

## 10. Tesztek eredményei

### Terheléselosztás a backend replikák között (`/api/info`)

```text
{"hostname":"python-backend-867d567d4-jqthf","version":"1.0"}
{"hostname":"python-backend-867d567d4-cv79p","version":"1.0"}
{"hostname":"python-backend-867d567d4-pqrpd","version":"1.0"}
```

### Nagy terhelés: CPU-fogyasztás és HPA felskálázás (2 -> 4 -> 5)

```text
NAME         REFERENCE                   TARGETS         MINPODS   MAXPODS   REPLICAS   AGE
python-hpa   Deployment/python-backend   cpu: 466%/50%   2         5         4          2m6s
python-hpa   Deployment/python-backend   cpu: 449%/50%   2         5         5          2m40s

NAME                                     CPU(cores)   MEMORY(bytes)
nginx-frontend-57ddd759cc-fmdnf          0m           7Mi
python-backend-867d567d4-2xz4f           443m         26Mi
python-backend-867d567d4-cv79p           438m         27Mi
python-backend-867d567d4-jqthf           440m         26Mi
python-backend-867d567d4-pqrpd           384m         26Mi
python-backend-867d567d4-qq28m           463m         26Mi
python-load-generator-64b6f9499d-w8l9c   3m           27Mi
```

### HPA visszaskálázás (5 -> 2)

```text
NAME         REFERENCE                   TARGETS        MINPODS   MAXPODS   REPLICAS   AGE
python-hpa   Deployment/python-backend   cpu: 12%/50%   2         5         5          10m
python-hpa   Deployment/python-backend   cpu: 20%/50%   2         5         2          15m
```

### Hibatűrés (pod törlése és helyreállás)

```text
pod "python-backend-867d567d4-pqrpd" deleted from bhs9w8 namespace
python-backend-867d567d4-7gkhh           1/1     Running   0          32s

pod "nginx-frontend-57ddd759cc-fmdnf" deleted from bhs9w8 namespace
nginx-frontend-57ddd759cc-4nq2g          1/1     Running   0          2s
```

Ismételt ellenőrzés a Helm-mel telepített alkalmazáson (a kéréseket a `kubectl port-forward svc/nginx-frontend 30080:80 -n bhs9w8` alagúton keresztül küldtem, lásd a 11. fejezet megjegyzéseit):

```text
pod "python-backend-867d567d4-r6sb7" deleted from bhs9w8 namespace
python-backend-867d567d4-4dwch           1/1     Running   0          31s
{"hostname":"python-backend-867d567d4-xfpdp","version":"1.0"}
{"hostname":"python-backend-867d567d4-4dwch","version":"1.0"}

pod "nginx-frontend-55c86589b-cnsch" deleted from bhs9w8 namespace
nginx-frontend-55c86589b-jl9v8           1/1     Running   0          1s
HTTP 000   (az alagút újracsatlakozása)
HTTP 200   (a további 9 kérés mind 200)
```

### Rolling update (`python-homework:1.0` -> `2.0`)

```text
deployment.apps/python-backend image updated
deployment "python-backend" successfully rolled out
{"application":"Kubernetes homework","message":"Hello from Python v2.0!"}
```

### Helm telepítés, frissítés és eltávolítás

```text
1 chart(s) linted, 0 chart(s) failed
Release "webapp" does not exist. Installing it now. (REVISION: 1, STATUS: deployed)
Release "webapp" has been upgraded. Happy Helming! (REVISION: 2, STATUS: deployed)
release "webapp" uninstalled
```

### Képernyőképek

![Frontend](screenshots/frontend.png)
![Terheléselosztás](screenshots/hostnames.png)
![HPA felskálázás](screenshots/hpa-scaleup.png)
![HPA visszaskálázás](screenshots/hpa-scaledown.png)

### Helm telepítés és frissítés (`./deploy.sh`)

![Helm Deploy](screenshots/helm-deploy.png)

### Közepes terhelés, node-metrikák és a HPA leírása

![Közepes terhelés és HPA describe](screenshots/medium-load-hpa.png)

*Megjegyzés: a Helm chart neve `bhs9w8hw` (kisbetűs), mert a Helm chartnevek a Helm elnevezési konvenciója szerint kisbetűsek.*

## 11. Mért terhelési kísérletek és megjegyzések

### Terhelési kísérletek

| Kísérlet | requestInterval / computeDuration / concurrentRequests | Megfigyelt eredmény |
|---|---|---|
| Alacsony | 10 / 1 / 1 | ~17-28% CPU, 2 Python replika |
| Közepes | 7 / 1 / 1 | a HPA 3 replikára skálázott fel |
| Magas | 1 / 10 / 10 | ~466% CPU, a HPA a maximális 5 replikára skálázott fel |

A terhelés megszüntetése után (visszaállítás 10 / 1 / 1-re) a HPA a stabilizációs ablak lejárta után visszaskálázta a Deploymentet 2 replikára (lásd a visszaskálázásról készült képernyőképet).

### Megjegyzések

- Ha a `hpa.enabled: true`, a `python-backend` Deployment nem állítja be a `spec.replicas` mezőt, a replikaszámot a HPA kezeli (`minReplicas: 2`). A mezőt a chartból beállítani minden `helm upgrade`-nél ütközne a HPA-val. A `python.replicas` érték akkor érvényes, ha a HPA ki van kapcsolva. Friss telepítéskor a Deployment ezért 1 replikával indul, és a HPA emeli 2-re, amint elérhetők a metrikák.
- Az Nginx és a load generator Deploymentek pod sablonjában `checksum/config` annotáció van, így a ConfigMap módosítása `helm upgrade`-kor automatikusan új rolloutot indít (nem kell kézzel újraindítani).
- Névtér: az összes erőforrás a `bhs9w8` névtérben fut (Neptun-kód), ahogy a feladat technikai megkötései előírják.
- A `python-homework:1.0` image helyben épül (`imagePullPolicy: IfNotPresent`). Kind klaszteren előbb be kell tölteni: `kind load docker-image python-homework:1.0`.
- Ezen a Docker Desktop klaszteren a NodePort (30080) a tesztelés során nem mindig volt elérhető a gazdagépről, ezért a tesztek egy részéhez a `kubectl port-forward svc/nginx-frontend 30080:80 -n bhs9w8` parancsot használtam. A NodePort Service a követelményeknek megfelelően telepítve van.

### Kiegészítő ellenőrző kimenetek

#### Nginx HTML frissítése a ConfigMapen keresztül (8.1)

```text
Előtte:  <h1>Two-Tier Web Application (BHS9W8)</h1>
Utána:   <h1>Two-Tier Web Application (BHS9W8) - Updated</h1>
```

A ConfigMapet a Helm sablonban módosítottam, majd lefuttattam a `./deploy.sh` szkriptet. A `checksum/config` annotáció miatt a Kubernetes automatikusan új Nginx podot indított.

#### A load generator konfigurációjának módosítása Helmmel (8.3, 9.5.E)

```text
$ helm get values webapp -n bhs9w8 --all | Select-String "requestInterval"
    requestInterval: 7

REVISION  STATUS      DESCRIPTION
1         superseded  Install complete
2         deployed    Upgrade complete
```

#### Helm uninstall

```text
$ helm uninstall webapp -n bhs9w8
release "webapp" uninstalled
$ kubectl get ns bhs9w8
NAME     STATUS   AGE
bhs9w8   Active   139m
```

A chart minden erőforrása eltűnt (a megmaradt podok `Terminating` állapotban voltak), a névtér megmaradt. Ezután a `./deploy.sh` ugyanazzal a szkripttel újra telepítette a release-t.
