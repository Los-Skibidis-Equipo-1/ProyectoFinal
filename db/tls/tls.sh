#!/bin/sh
# =====================================================================
# A14 · TLS de PostgreSQL entre los nodos: lo que corre DENTRO de los
# contenedores. Lo llama db/tls/tls.ps1; no hace falta correrlo a mano.
#
#   tls.sh ca        DIR                  crea la CA del equipo en DIR (si no existe)
#   tls.sh solicitud NODO                 llave privada + solicitud del nodo (en $PGDATA/tls)
#   tls.sh firmar    DIR CSR NODO IP OUT  la CA firma la solicitud de NODO para la IP dada
#   tls.sh activar                        enciende TLS y pasa las suscripciones a verify-full
#   tls.sh probar    IP_NORTE IP_CENTRO IP_SUR   (necesita PG_PASS_REPLICA)
#
# Llaves privadas:
#   * la de la CA vive solo en el volumen Docker `plantas-ca` de Alexa;
#   * la de cada nodo se crea dentro de su contenedor ($PGDATA/tls/server.key,
#     permisos 600 del usuario postgres) y nunca sale de ahí.
# Lo que viaja (por git) son la solicitud (.csr) y el certificado (.crt):
# no son secretos.
#
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
set -eu

fallar() { echo "ERROR: $*" >&2; exit 1; }
command -v openssl >/dev/null 2>&1 || fallar "este contenedor no tiene openssl"

PGDATA="${PGDATA:-/var/lib/postgresql/data}"
TLS="$PGDATA/tls"
DIAS_CA=730      # 2 años: dura todo el proyecto
DIAS_NODO=365

psql_local() { psql -X -q -v ON_ERROR_STOP=1 -U postgres -d plantas "$@"; }

case "${1:-}" in

ca)
    DIR="${2:?falta DIR}"
    if [ -f "$DIR/ca.key" ]; then
        echo "La CA ya existe: no se crea otra (si se crea otra, hay que volver a firmar los 3 nodos)."
    else
        umask 077
        openssl req -x509 -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
            -keyout "$DIR/ca.key" -out "$DIR/ca.crt" -days "$DIAS_CA" -sha256 \
            -subj "/O=Los Skibidis/CN=CA del proyecto de plantas" \
            -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
            -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
        chmod 600 "$DIR/ca.key"; chmod 644 "$DIR/ca.crt"
        echo "CA creada."
    fi
    openssl x509 -in "$DIR/ca.crt" -noout -subject -enddate -fingerprint -sha256
    ;;

solicitud)
    NODO="${2:?falta NODO}"
    case "$NODO" in norte|centro|sur) ;; *) fallar "NODO debe ser norte, centro o sur";; esac
    umask 077
    mkdir -p "$TLS"
    if [ -f "$TLS/server.key" ]; then
        echo "La llave privada del nodo ya existe: se reutiliza."
    else
        openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$TLS/server.key" 2>/dev/null
        echo "Llave privada creada en $TLS/server.key (no sale del contenedor)."
    fi
    chmod 600 "$TLS/server.key"
    openssl req -new -key "$TLS/server.key" -out "$TLS/server.csr" -sha256 \
        -subj "/O=Los Skibidis/CN=pg-$NODO" 2>/dev/null
    chmod 644 "$TLS/server.csr"
    echo "Solicitud lista: $TLS/server.csr"
    ;;

firmar)
    DIR="${2:?falta DIR}"; CSR="${3:?falta CSR}"; NODO="${4:?falta NODO}"; IP="${5:?falta IP}"; OUT="${6:?falta OUT}"
    [ -f "$DIR/ca.key" ] || fallar "no hay CA en $DIR (corre primero la fase ca)"
    openssl req -in "$CSR" -noout -verify >/dev/null 2>&1 || fallar "la solicitud $CSR está dañada o no está firmada por su llave"
    CN=$(openssl req -in "$CSR" -noout -subject | sed -n 's/.*CN *= *\([^,/]*\).*/\1/p')
    [ "$CN" = "pg-$NODO" ] || fallar "la solicitud dice CN=$CN y debería decir pg-$NODO"
    EXT=$(mktemp)
    # El nombre que vale es la IP de la VPN: con verify-full el cliente
    # comprueba que el certificado sea de la IP a la que se conectó.
    printf '%s\n' "basicConstraints=critical,CA:FALSE" \
        "keyUsage=critical,digitalSignature" \
        "extendedKeyUsage=serverAuth" \
        "subjectAltName=IP:$IP,DNS:pg-$NODO" > "$EXT"
    openssl x509 -req -in "$CSR" -CA "$DIR/ca.crt" -CAkey "$DIR/ca.key" -CAcreateserial \
        -out "$OUT" -days "$DIAS_NODO" -sha256 -extfile "$EXT" 2>/dev/null
    rm -f "$EXT"
    openssl verify -CAfile "$DIR/ca.crt" "$OUT" >/dev/null || fallar "el certificado firmado no verifica"
    echo "Firmado: pg-$NODO para $IP"
    openssl x509 -in "$OUT" -noout -subject -enddate -ext subjectAltName | sed 's/^/   /'
    ;;

activar)
    for f in server.key server.crt ca.crt; do [ -f "$TLS/$f" ] || fallar "falta $TLS/$f"; done
    openssl verify -CAfile "$TLS/ca.crt" "$TLS/server.crt" >/dev/null 2>&1 \
        || fallar "server.crt no está firmado por la CA del equipo"
    # El certificado debe ser de ESTA llave (por si se copió el de otro nodo).
    a=$(openssl x509 -in "$TLS/server.crt" -noout -pubkey | openssl sha256)
    b=$(openssl pkey -in "$TLS/server.key" -pubout | openssl sha256)
    [ "$a" = "$b" ] || fallar "server.crt no corresponde a la llave de este nodo (¿copiaste el certificado de otro nodo?)"
    chmod 600 "$TLS/server.key"; chmod 644 "$TLS/server.crt" "$TLS/ca.crt"

    psql_local -c "ALTER SYSTEM SET ssl = on" \
               -c "ALTER SYSTEM SET ssl_cert_file = '$TLS/server.crt'" \
               -c "ALTER SYSTEM SET ssl_key_file = '$TLS/server.key'" \
               -c "ALTER SYSTEM SET ssl_min_protocol_version = 'TLSv1.3'" \
               -c "SELECT pg_reload_conf()" >/dev/null
    sleep 1
    [ "$(psql_local -tAc 'SHOW ssl')" = "on" ] || fallar "PostgreSQL no encendió TLS (revisa docker logs pg-nodo)"
    echo "TLS encendido (mínimo TLS 1.3)."

    # Suscripciones: de sslmode=prefer a verify-full con la CA del equipo.
    # ALTER SUBSCRIPTION ... CONNECTION no crea slots, así que no se traba
    # aunque los 3 nodos lo hagan al mismo tiempo.
    psql_local -tA <<SQL
SELECT format('ALTER SUBSCRIPTION %I CONNECTION %L', subname,
              regexp_replace(regexp_replace(subconninfo, '\s*sslrootcert=\S+', '', 'g'),
                             '\s*sslmode=\S+', '', 'g')
              || ' sslmode=verify-full sslrootcert=$TLS/ca.crt')
FROM pg_subscription \gexec
SQL
    n=$(psql_local -tAc "SELECT count(*) FROM pg_subscription WHERE subconninfo LIKE '%sslmode=verify-full%'")
    echo "Suscripciones en verify-full: $n"
    ;;

probar)
    IPN="${2:?}"; IPC="${3:?}"; IPS="${4:?}"
    : "${PG_PASS_REPLICA:?falta PG_PASS_REPLICA}"
    export PGPASSWORD="$PG_PASS_REPLICA"
    PUERTO="${PUERTO_REMOTO:-5432}"
    fallos=0
    ok()   { echo "OK    $*"; }
    mal()  { echo "FALLO $*"; fallos=$((fallos + 1)); }
    for par in "norte:$IPN" "centro:$IPC" "sur:$IPS"; do
        n=${par%%:*}; ip=${par#*:}
        base="host=$ip port=$PUERTO dbname=plantas user=plantas_replica connect_timeout=5"
        # 1. Sin TLS: debe rechazarse.
        if salida=$(psql -X -tA "$base sslmode=disable" -c "SELECT 1" 2>&1); then
            mal "$n acepta una conexión SIN TLS"
        elif echo "$salida" | grep -q "no encryption"; then
            ok "$n rechaza la conexión sin TLS (pg_hba: no encryption)"
        else
            mal "$n no respondió como se esperaba sin TLS: $(echo "$salida" | head -1)"
        fi
        # 2. Con TLS y verificando que el certificado sea de esa IP y de la CA del equipo.
        if r=$(psql -X -tA "$base sslmode=verify-full sslrootcert=$TLS/ca.crt" \
               -c "SELECT version || ' ' || cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid()" 2>&1); then
            ok "$n acepta TLS verificado ($r)"
        else
            mal "$n no acepta TLS verificado: $(echo "$r" | head -1)"
        fi
    done
    # 3. Las suscripciones de este nodo usan verify-full y están recibiendo.
    s=$(psql_local -tAc "SELECT count(*) FILTER (WHERE subconninfo NOT LIKE '%sslmode=verify-full%') FROM pg_subscription")
    [ "$s" = "0" ] && ok "todas las suscripciones de este nodo usan sslmode=verify-full" \
                   || mal "$s suscripciones sin verify-full"
    # 4. Lo que otros nodos copian de aquí viaja cifrado.
    psql_local -tA -F ' | ' -c "SELECT r.application_name, s.ssl, s.version FROM pg_stat_replication r JOIN pg_stat_ssl s USING (pid) ORDER BY 1" \
        | while read -r linea; do echo "      copia hacia otro nodo: $linea"; done
    sin=$(psql_local -tAc "SELECT count(*) FROM pg_stat_replication r JOIN pg_stat_ssl s USING (pid) WHERE NOT s.ssl")
    con=$(psql_local -tAc "SELECT count(*) FROM pg_stat_replication r JOIN pg_stat_ssl s USING (pid) WHERE s.ssl")
    if [ "$sin" = "0" ] && [ "$con" -gt 0 ]; then ok "las $con copias que salen de este nodo van cifradas"
    else mal "copias que salen de este nodo: $con cifradas y $sin sin cifrar"; fi
    echo
    [ "$fallos" -eq 0 ] && echo "Pruebas de A14 en este nodo: todas OK" || echo "Pruebas de A14 en este nodo: $fallos FALLO(S)"
    [ "$fallos" -eq 0 ]
    ;;

*)
    fallar "uso: tls.sh ca|solicitud|firmar|activar|probar ..."
    ;;
esac
