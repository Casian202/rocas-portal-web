#!/bin/bash
set -e

echo "============================================================"
echo "🚀 PORNIRE BACKEND - VERIFICARE MIGRĂRI"
echo "============================================================"
echo ""

# Dacă POSTGRES_HOST nu e setat (ex: celery-worker, flower), sari peste migrări
if [ -z "$POSTGRES_HOST" ]; then
    echo "⏭️  POSTGRES_HOST nu e setat – salt migrări (container non-backend)."
    echo ""
    exec "$@"
fi

# Așteaptă ca PostgreSQL să fie gata
echo "⏳ Aștept PostgreSQL să fie gata..."
while ! pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" > /dev/null 2>&1; do
    sleep 1
done
echo "✅ PostgreSQL este gata!"
echo ""

# Aplică migrările SQL dacă există
MIGRATION_DIR="/app/migrations"
if [ -d "$MIGRATION_DIR" ]; then
    echo "📋 Verificare migrări în $MIGRATION_DIR..."
    
    # Crează tabela de tracking pentru migrări dacă nu există
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<-EOSQL
        CREATE TABLE IF NOT EXISTS schema_migrations (
            filename VARCHAR(255) PRIMARY KEY,
            applied_at TIMESTAMP DEFAULT NOW()
        );
EOSQL
    
    # Aplică fiecare migrare care nu a fost aplicată încă
    for migration_file in "$MIGRATION_DIR"/*.sql; do
        if [ -f "$migration_file" ]; then
            filename=$(basename "$migration_file")
            
            # Verifică dacă migrarea a fost deja aplicată
            already_applied=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT COUNT(*) FROM schema_migrations WHERE filename='$filename';" | tr -d ' ')
            
            if [ "$already_applied" -eq "0" ]; then
                echo "📝 Aplicare migrare: $filename"
                
                if PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "$migration_file"; then
                    # Marchează migrarea ca aplicată
                    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "INSERT INTO schema_migrations (filename) VALUES ('$filename');"
                    echo "✅ Migrare aplicată cu succes: $filename"
                else
                    echo "❌ Eroare la aplicarea migrării: $filename"
                    echo "⚠️  Continuăm totuși..."
                fi
            else
                echo "⏭️  Migrare deja aplicată: $filename"
            fi
        fi
    done
    echo ""
else
    echo "⚠️  Directorul de migrări nu există: $MIGRATION_DIR"
    echo ""
fi

echo "============================================================"
echo "🔧 INIȚIALIZARE / VERIFICARE TABELE BAZĂ DE DATE"
echo "============================================================"
echo ""

# Rulează init_database.py pentru a crea/verifica tabelele
if [ -f "/app/init_database.py" ]; then
    echo "📊 Rulare init_database.py pentru verificare tabele..."
    if python /app/init_database.py; then
        echo "✅ Tabele verificate/create cu succes!"
    else
        echo "⚠️  Eroare la verificarea tabelelor, dar continuăm..."
    fi
    echo ""
else
    echo "⚠️  Fișierul init_database.py nu a fost găsit"
    echo ""
fi

echo "============================================================"
echo "✅ MIGRĂRI COMPLETATE - VERIFICARE HEALTH CHECK"
echo "============================================================"
echo ""

# Health check - verifică existența tabelelor și coloanelor critice
echo "🩺 Verificare tabele și coloane critice..."
HEALTH_OK=true

TABLES_CHECK="users tickets notifications forms form_questions form_answers form_table_entries applications categories slas"
for tbl in $TABLES_CHECK; do
    exists=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name='$tbl');" 2>/dev/null | tr -d ' ')
    if [ "$exists" = "t" ]; then
        echo "  ✅ Tabel: $tbl"
    else
        echo "  ❌ Tabel lipsă: $tbl"
        HEALTH_OK=false
    fi
done

# Verifică coloane critice (cele adăugate recent prin migrări)
check_column() {
    local table=$1
    local column=$2
    exists=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT EXISTS (SELECT FROM information_schema.columns WHERE table_name='$table' AND column_name='$column');" 2>/dev/null | tr -d ' ')
    if [ "$exists" = "t" ]; then
        echo "  ✅ Coloană: $table.$column"
    else
        echo "  ⚠️  Coloană lipsă: $table.$column - se adaugă automat..."
        PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "ALTER TABLE $table ADD COLUMN IF NOT EXISTS $column VARCHAR;" 2>/dev/null
        HEALTH_OK=false
    fi
}

# Verifică existența unei tabele punctuale (folosită pentru cele adăugate
# recent prin migrări și care nu sunt în TABLES_CHECK de mai sus).
check_table() {
    local table=$1
    exists=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name='$table');" 2>/dev/null | tr -d ' ')
    if [ "$exists" = "t" ]; then
        echo "  ✅ Tabel: $table"
    else
        echo "  ⚠️  Tabel lipsă: $table - se creează automat..."
        PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE TABLE IF NOT EXISTS $table (key VARCHAR(128) PRIMARY KEY, value TEXT, updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT NOW());" 2>/dev/null
        HEALTH_OK=false
    fi
}

check_column "notifications" "form_id"
check_column "notifications" "application_id"
check_column "forms" "table_public_cells"
# GDPR self-service deletion + consent version (added by add_gdpr_text_version.sql)
check_column "users" "gdpr_accepted_version"
check_column "users" "deletion_requested_at"

# Portal settings (Postgres-backed runtime config) - add_gdpr_text_version.sql
# creates this too, but check anyway in case the migration ran before
# the table itself existed on a partially migrated database.
check_table "portal_settings"

# GDPR retention marker columns (Art. 5(1)(e)) - add_retention_marker_columns.sql
for table in users tickets comments user_login_activities ai_chat_sessions video_progress document_progress notifications; do
    check_column "$table" "retention_expired"
    check_column "$table" "retention_expired_at"
done

if [ "$HEALTH_OK" = true ]; then
    echo ""
    echo "✅ Toate tabelele și coloanele sunt prezente!"
else
    echo ""
    echo "⚠️  Unele elemente lipseau - au fost adăugate automat"
fi

# ========================================================================
# REPARARE AUTOMATĂ: asigură că tabela themes există și are light + dark cu
# palate complete (tailwind + overrides inclus). Folosește seed_themes_complete.sql
# care e idempotent și folosește exact culorile dezvoltate local.
# ========================================================================
echo ""
echo "🎨 Verificare teme (light/dark)..."
THEME_COUNT=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT COUNT(*) FROM themes;" 2>/dev/null | tr -d ' ' || echo "0")

if [ "${THEME_COUNT:-0}" -ge 2 ]; then
    echo "  ✅ Tabela themes are $THEME_COUNT rânduri"
else
    echo "  ⚠️  Tabela themes e goală sau lipsă ($THEME_COUNT rânduri) — aplic seed..."
    if [ -f "/app/migrations/seed_themes_complete.sql" ]; then
        PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -f /app/migrations/seed_themes_complete.sql >/dev/null 2>&1
        echo "  ✅ Teme light + dark inserate cu palete complete"
    else
        echo "  ❌ Fișierul seed_themes_complete.sql lipsește — contactează admin"
    fi
fi

# ========================================================================
# REPARARE AUTOMATĂ: asigură procesele default (Process 406, Design Studio,
# AquaQuiz, AqaPdf) — vizibile în tab-ul "Procese" din AdminDashboard.
# Idempotent prin WHERE NOT EXISTS pe name + ON CONFLICT DO NOTHING.
# ========================================================================
echo ""
echo "⚙️  Verificare procese default..."

# PAS 0: Curăță duplicatele existente (idempotent). Necesar pentru DB-uri
# pe care seed_default_processes.sql a fost rulat anterior fără WHERE
# NOT EXISTS, lăsând rânduri duplicate. Migrarea e safe de rulat mereu:
# dacă nu există duplicate, nu șterge nimic, doar (re)creează UNIQUE INDEX.
if [ -f "/app/migrations/dedupe_processes_unique.sql" ]; then
    DUP_BEFORE=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT COUNT(*) FROM processes;" 2>/dev/null | tr -d ' ' || echo "0")
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -f /app/migrations/dedupe_processes_unique.sql >/dev/null 2>&1 || echo "⚠️  dedupe_processes_unique.sql a eșuat, continuăm..."
    DUP_AFTER=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT COUNT(*) FROM processes;" 2>/dev/null | tr -d ' ' || echo "0")
    if [ "${DUP_BEFORE:-0}" -gt "${DUP_AFTER:-0}" ]; then
        echo "  🧹 Șterse $((DUP_BEFORE - DUP_AFTER)) procese duplicate (rămase: $DUP_AFTER)"
    fi
fi

PROC_COUNT=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT COUNT(*) FROM processes WHERE category='Processes' AND status='active';" 2>/dev/null | tr -d ' ' || echo "0")
if [ "${PROC_COUNT:-0}" -ge 4 ]; then
    echo "  ✅ Tabela processes are $PROC_COUNT procese active default"
else
    echo "  ⚠️  Procese default lipsă ($PROC_COUNT) — aplic seed..."
    if [ -f "/app/migrations/seed_default_processes.sql" ]; then
        PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -f /app/migrations/seed_default_processes.sql >/dev/null 2>&1
        echo "  ✅ Procese default inserate (Process 406, Design Studio, AquaQuiz, AqaPdf)"
    else
        echo "  ❌ Fișierul seed_default_processes.sql lipsește — contactează admin"
    fi
fi

echo ""
echo "============================================================"
echo "🌱 SEED DATE INIȚIALE (AquaSmart, categorii)"
echo "============================================================"
echo ""

# Rulează fix_admin_dark_bg.py - curăță backgroundColor din AdminDashboard
# pentru a permite dark mode corect (altfel inline style pe <main> bate clasele .dark)
if [ -f "/app/fix_admin_dark_bg.py" ]; then
    echo "🎨 Rulare fix_admin_dark_bg.py pentru a permite dark mode pe AdminDashboard..."
    if python /app/fix_admin_dark_bg.py; then
        echo "✅ Fix dark mode AdminDashboard aplicat!"
    else
        echo "⚠️  Eroare la fix dark mode AdminDashboard, dar continuăm..."
    fi
    echo ""
fi

echo ""
echo "============================================================"
echo "🌱 SEED DATE INIȚIALE"
echo "============================================================"
echo ""

# pentru siguranță (idempotente: CREATE TABLE IF NOT EXISTS / ADD COLUMN IF
# NOT EXISTS / ON CONFLICT DO NOTHING), chiar dacă bucla generică de migrări
# de mai sus le-a aplicat deja.
PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /app/migrations/add_application_gradient_column.sql 2>/dev/null || true
echo ""

echo ""
echo "============================================================"
echo "🚀 PORNIRE APLICAȚIE"
echo "============================================================"
echo ""

# Pornește aplicația
exec "$@"
