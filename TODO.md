# TODO — ACE Telemetry Coach

## 1. Comparaison de tours sur un même circuit

### But
Permettre de superposer 2-4 tours du même circuit pour identifier où le temps se gagne ou se perd (vitesse mini en virage, ouverture de gaz, freinage tardif, ligne).

### État actuel
- Le schéma stocke déjà tout ce qu'il faut : sessions(track, track_length), laps(lap_number, lap_time_ms, session_id), telemetry(track_position, pos_x/y/z, speed_kmh, throttle, brake, steer_angle, gear, rpm, accG×3).
- Les routes existantes :
  - `GET /laps/{id}/samples` → samples d'un seul tour.
  - `GET /sessions` → liste, mais pas filtrable par track.
  - Pas d'endpoint de comparaison.
- Côté dashboard, les charts ([InputsTrace](apps/dashboard/src/components/charts/), GForceTrace, TemperatureTrace, CircuitMap) acceptent un seul jeu de samples.

### Plan d'implémentation

**Backend (small):**
1. Endpoint `GET /laps?track=<track_name>&limit=20` : retourne les tours d'un même circuit, triés par chrono.
2. Endpoint `GET /laps/compare?ids=1,2,3` : retourne `[{lap_id, lap_time_ms, samples: [...]}]`. Limite à 4 tours pour garder le payload raisonnable.
3. Downsampler côté serveur (déjà présent dans `_fetch_samples` avec param `downsample`) — l'appeler par défaut à 2-3 pour les charts comparatifs (1500 → 500 pts).
4. Aligner les tours sur `track_position` (0..1) plutôt que `timestamp_ms` pour comparer apex à apex, pas chrono à chrono.

**Frontend (medium):**
1. Page `laps/$lapId.tsx` : ajouter un composant `<LapComparePicker>` à côté du titre — dropdown multi-select alimenté par `GET /laps?track=...&limit=20`, en excluant le tour courant.
2. Quand 1+ tours sélectionnés, refetch via `/laps/compare?ids=...&include=current`.
3. Adapter les charts pour accepter `series: Array<{lapId, color, samples}>`. Recharts gère déjà bien les multi-Line.
4. Légende + couleur racing : tour courant en `--color-accent` (jaune), tours comparés en cyan/orange/violet (palette pré-définie).
5. Ajouter une **delta table** sous le chart vitesse : par virage, écart de vitesse mini et écart de temps cumulé au sortir du virage. Ça donne tout de suite "tu perds 0.2s à T3" sans lire les courbes.

**Effort estimé :** 1-2 jours dev pour la version utilisable, sans la delta table. +0.5 jour pour la table.

**Décisions à confirmer avant de partir :**
- a) Comparer aligné sur `track_position` (apex à apex) ou sur `timestamp_ms` (chrono à chrono) ? **Recommandation : `track_position`**, c'est ce qui a du sens pour le coach.
- b) Quand graphics page d'ACE Evo sera publiée par Kunos, `track_position` viendra de `gfx.normalizedCarPosition`. Aujourd'hui, on l'estime via `distance_intégrée / track_length` — précision +/- 5% par tour. C'est acceptable pour de la comparaison visuelle, à vérifier sur les premières comparaisons réelles.

---

## 2. Entraîner un modèle sur les données accumulées

### Hypothèse de travail
À mesure que les sessions s'accumulent (plusieurs heures de roulage sur N circuits, M voitures), on peut bâtir un coach plus personnalisé qu'un LLM générique. Plusieurs angles, par ordre de complexité croissante :

### Option A — Référence "best lap" + heuristiques (rapide, fort retour)
**Idée :** pour chaque (car, track) on garde le meilleur tour valide. Le coach compare le tour courant à ce référent et calcule un delta de vitesse / freinage / sortie de virage à chaque section. Pas de ML, juste de la stats.

**Données nécessaires :** ce qu'on a déjà.
**Effort :** 1-2 jours.
**Retour :** énorme. C'est ce que font les pros (Race Engineer + delta T). Le LLM peut générer le commentaire à partir des deltas.

**Verdict :** à faire avant tout le reste. Souvent ça suffit.

### Option B — Modèle de pilotage "ghost" (imitation learning)
**Idée :** entraîner un petit modèle qui prédit les inputs (throttle, brake, steer) optimaux étant donné l'état courant (speed, gear, position, lateral G, etc.). Données d'entraînement = les samples des meilleurs tours.

**Architecture candidate :**
- Tabular regression (XGBoost / LightGBM) — facile à entraîner sur quelques milliers de samples, baseline solide.
- 1D-CNN ou small Transformer sur fenêtre glissante de 1-2s de samples — capture le timing du freinage.

**Données nécessaires :** ~50-100 tours validés par (car, track) pour un modèle décent. Aujourd'hui : 0.
**Effort :** 1 semaine pour la version XGBoost + intégration dashboard.
**Retour :** moyen. Le modèle reproduit ce qui marche pour TOI, ne fait pas de meta-coaching.

### Option C — Fine-tune du LLM coach (long terme)
**Idée :** générer un dataset {télémétrie résumée, conseils du coach humain ou validés} et fine-tuner qwen3:8b (rester local, plus rapide). Le coach devient progressivement plus pertinent pour TES patterns.

**Données nécessaires :** dataset annoté — typiquement 500-1000 exemples (lap_summary, conseils). Pas faisable sans effort d'annotation manuelle.
**Effort :** 2-3 semaines, dont la majorité d'annotation.
**Retour :** discutable tant que le LLM générique fait le job correctement.

### Option D — Détection d'anti-patterns (anomalies)
**Idée :** modèle non supervisé (isolation forest, autoencoder) qui apprend ta signature "normale" et flagge les samples / sections atypiques. Utile pour repérer un freinage manqué, une perte d'adhérence, un trail-braking foiré.

**Données nécessaires :** une trentaine de tours valides par (car, track).
**Effort :** 3-4 jours.
**Retour :** complémentaire à A. Sert au coach IA pour cibler ses remarques.

### Ordre de priorité recommandé
1. **Option A** (best-lap delta) dès qu'on a 5-10 tours valides par circuit.
2. Brancher Option A dans le system prompt du LLM — il aura une référence concrète à comparer.
3. Option D quand 30+ tours par circuit.
4. Option B éventuellement si A+D ne suffisent pas.
5. Option C reste hypothétique, seulement si on veut un coach très personnalisé.

### Pré-requis techniques pour faire de la donnée propre
- **Validation des tours** : aujourd'hui `is_valid` est toujours `True`. Il faut détecter et marquer invalide : sortie de piste (heading vs trajectoire), pit-in/out, accident (G > 4g, dommage > 0). Sans ça le best-lap sera pollué par des tours moisis.
- **Conditions environnementales** : ajouter dans `sessions` : température air/piste, humidité, état pneus, charge essence. Sans ça on compare des tours non comparables.
- **Setup de voiture** : pour fine, le setup change tout. À capturer au moins la version (ID de setup ACE) si exposé un jour.
- **Export dataset** : endpoint `GET /datasets/export?track=X&car=Y&format=parquet` qui sort un parquet propre prêt pour pandas/polars. À écrire quand on aura besoin pour entraîner.

---

## 3. Autres points en suspens

- **Trouver l'offset de `carModel` dans le static page** : aujourd'hui contourné par `manual_car` override. À ré-essayer périodiquement quand une nouvelle version d'ACE Evo sort.
- **Surveiller le retour de la graphics page** : quand Kunos commencera à la peupler, basculer du mode physics-only vers le mode normal (lap detection native via `gfx.completedLaps`, position via `gfx.normalizedCarPosition`). Le code détecte automatiquement via `is_graphics_populated()`.
- **Détection pit-in/out** : actuellement gérée par `gfx.isInPitLane` (toujours 0 en mode physics-only). Heuristique de remplacement : vitesse < 60 km/h ET position connue dans la zone des stands ? Difficile sans connaître la géométrie du circuit.
- **Validation des tours** : voir prerequis ML ci-dessus.
