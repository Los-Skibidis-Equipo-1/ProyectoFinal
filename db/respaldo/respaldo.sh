#!/bin/sh
# =====================================================================
# A17 · Respaldo cifrado y recuperación de un nodo de PostgreSQL.
# Corre DENTRO de los contenedores; lo llama db/respaldo/respaldo.ps1.
#
#   respaldo.sh respaldar NODO SALIDA      respaldo cifrado del nodo -> SALIDA/respaldo_<nodo>_<fecha>.enc
#   respaldo.sh restaurar ARCHIVO          verifica, descifra y restaura en ESTE servidor (vacío)
#   respaldo.sh comparar                   filas restauradas contra el manifiesto del respaldo
#
# Qué lleva el respaldo (un .tar cifrado):
#   plantas.dump    pg_dump -Fc de la base (esquema, datos, permisos y la
#                   configuración de la base: app.region_local, etc.)
#   roles.sql       pg_dumpall --roles-only --no-role-passwords (las cuentas
#                   y su configuración, SIN contraseñas: se vuelven a poner
#                   con 06_roles.sql y el .env)
#   manifiesto.txt  nodo, fecha, versión y filas exactas de cada tabla
#
# Cifrado: AES-256-CBC con llave derivada por PBKDF2 (600 000 vueltas) de
# RESPALDO_PASS, y después un HMAC-SHA256 del archivo cifrado (cifrar y
# luego autenticar): si alguien cambia un byte, la restauración se niega
# antes de descifrar. La llave del HMAC se deriva aparte de la del cifrado.
# RESPALDO_PASS llega por variable de entorno, nunca en un archivo.
#
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
set -eu
umask 077
fallar() { echo "ERROR: $*" >&2; exit 1; }
command -v openssl >/dev/null 2>&1 || fallar "este contenedor no tiene openssl"
: "${RESPALDO_PASS:?falta RESPALDO_PASS (la misma en quien respalda y quien restaura)}"
[ "${#RESPALDO_PASS}" -ge 32 ] || fallar "RESPALDO_PASS debe tener 32 caracteres o más"
case "$RESPALDO_PASS" in *cambiar*) fallar "RESPALDO_PASS tiene el valor de ejemplo de .env.example";; esac

PSQL="psql -X -q -v ON_ERROR_STOP=1 -U postgres"
TRABAJO="${TMPDIR:-/tmp}/respaldo_trabajo"
llave_mac() { printf 'a17-mac:%s' "$RESPALDO_PASS" | openssl dgst -sha256 -r | cut -d' ' -f1; }
mac_de()    { openssl dgst -sha256 -mac HMAC -macopt "hexkey:$(llave_mac)" -r "$1" | cut -d' ' -f1; }

# Filas EXACTAS de cada tabla de app (count(*), no estimaciones).
conteos() {
    $PSQL -d plantas -tA -F '|' <<'SQL'
SELECT format('SELECT %L, count(*) FROM %I.%I', c.relname, n.nspname, c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'app' AND c.relkind IN ('r', 'p') AND NOT c.relispartition
ORDER BY c.relname \gexec
SQL
}

case "${1:-}" in

respaldar)
    NODO="${2:?falta NODO}"; SALIDA="${3:?falta SALIDA}"
    $PSQL -d plantas -tAc 'SELECT 1' >/dev/null 2>&1 || fallar "no hay conexión a la base plantas de este nodo"
    rm -rf "$TRABAJO"; mkdir -p "$TRABAJO" "$SALIDA"; chmod 700 "$TRABAJO"
    inicio=$(date +%s)
    {
        echo "nodo=$NODO"
        echo "fecha=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        echo "version=$($PSQL -d plantas -tAc 'SHOW server_version')"
        echo "region_local=$($PSQL -d plantas -tAc "SELECT current_setting('app.region_local', true)")"
        echo "tamano_base=$($PSQL -d plantas -tAc "SELECT pg_size_pretty(pg_database_size('plantas'))")"
        conteos | sed 's/^/filas:/'
    } > "$TRABAJO/manifiesto.txt"
    pg_dumpall -U postgres --roles-only --no-role-passwords > "$TRABAJO/roles.sql"
    pg_dump -U postgres -d plantas -Fc -Z 6 -f "$TRABAJO/plantas.dump"
    tar -C "$TRABAJO" -cf "$TRABAJO/respaldo.tar" manifiesto.txt roles.sql plantas.dump
    ARCHIVO="$SALIDA/respaldo_${NODO}_$(date -u +%Y%m%d_%H%M%S).enc"
    openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -salt \
        -pass env:RESPALDO_PASS -in "$TRABAJO/respaldo.tar" -out "$ARCHIVO"
    mac_de "$ARCHIVO" > "$ARCHIVO.hmac"
    rm -rf "$TRABAJO"          # ningún archivo sin cifrar se queda en el contenedor
    echo "Respaldo cifrado: $ARCHIVO ($(du -h "$ARCHIVO" | cut -f1), $(($(date +%s) - inicio)) s)"
    echo "Sello (HMAC-SHA256): $(cat "$ARCHIVO.hmac")"
    ;;

restaurar)
    ARCHIVO="${2:?falta ARCHIVO}"
    [ -f "$ARCHIVO" ] && [ -f "$ARCHIVO.hmac" ] || fallar "faltan $ARCHIVO o $ARCHIVO.hmac"
    inicio=$(date +%s)
    [ "$(mac_de "$ARCHIVO")" = "$(tr -d ' \r\n' < "$ARCHIVO.hmac")" ] \
        || fallar "el sello no coincide: el archivo se modificó o RESPALDO_PASS es otra. NO se restaura."
    echo "Sello correcto: el archivo no se modificó."
    rm -rf "$TRABAJO"; mkdir -p "$TRABAJO"; chmod 700 "$TRABAJO"
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 \
        -pass env:RESPALDO_PASS -in "$ARCHIVO" -out "$TRABAJO/respaldo.tar" \
        || fallar "no se pudo descifrar"
    tar -C "$TRABAJO" -xf "$TRABAJO/respaldo.tar"
    rm -f "$TRABAJO/respaldo.tar"
    echo "Respaldo del nodo $(sed -n 's/^nodo=//p' "$TRABAJO/manifiesto.txt") tomado el $(sed -n 's/^fecha=//p' "$TRABAJO/manifiesto.txt")"

    if $PSQL -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'plantas'" | grep -q 1; then
        fallar "este servidor ya tiene una base plantas: se restaura en uno vacío (respaldo.ps1 crea pg-restaurado)"
    fi
    # Las cuentas: 'postgres' ya existe y da un error esperado; lo demás debe entrar.
    psql -X -q -U postgres -d postgres -f "$TRABAJO/roles.sql" 2>&1 | grep -v 'role "postgres" already exists' || true
    # --create recrea la base CON su configuración (app.region_local...).
    # Sin publicaciones ni suscripciones: una copia restaurada no debe
    # conectarse a los nodos reales; la replicación se rearma con 09 y 10.
    pg_restore -U postgres -d postgres --create --exit-on-error \
        --no-publications --no-subscriptions "$TRABAJO/plantas.dump"
    $PSQL -d plantas -c 'ANALYZE' >/dev/null
    echo "Restaurado en $(($(date +%s) - inicio)) s."
    ;;

comparar)
    [ -f "$TRABAJO/manifiesto.txt" ] || fallar "no hay manifiesto (corre antes restaurar)"
    fallos=0
    echo "Tabla | filas en el respaldo | filas restauradas"
    conteos > "$TRABAJO/despues.txt"
    sed -n 's/^filas://p' "$TRABAJO/manifiesto.txt" > "$TRABAJO/antes.txt"
    while IFS='|' read -r tabla n; do
        m=$(sed -n "s/^$tabla|//p" "$TRABAJO/despues.txt")
        if [ "$n" = "$m" ]; then echo "OK    $tabla | $n | $m"; else echo "FALLO $tabla | $n | ${m:-no existe}"; fallos=$((fallos + 1)); fi
    done < "$TRABAJO/antes.txt"
    a=$(wc -l < "$TRABAJO/antes.txt"); b=$(wc -l < "$TRABAJO/despues.txt")
    [ "$a" = "$b" ] && echo "OK    mismas $a tablas" || { echo "FALLO $a tablas en el respaldo y $b restauradas"; fallos=$((fallos + 1)); }
    r=$(sed -n 's/^region_local=//p' "$TRABAJO/manifiesto.txt")
    s=$($PSQL -d plantas -tAc "SELECT current_setting('app.region_local', true)")
    [ "$r" = "$s" ] && echo "OK    configuración de la base: app.region_local = $s" \
                    || { echo "FALLO app.region_local: respaldo '$r', restaurada '$s'"; fallos=$((fallos + 1)); }
    rm -rf "$TRABAJO"          # ya no se necesita el respaldo descifrado
    [ "$fallos" -eq 0 ]
    ;;

*)
    fallar "uso: respaldo.sh respaldar|restaurar|comparar ..."
    ;;
esac
