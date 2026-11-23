-- Migrare: Adaugă coloana app_url la tabela applications
-- Data: 2026-02-10
-- Descriere: Adaugă un câmp pentru link-ul extern al aplicației

DO $$
BEGIN
    -- Adaugă coloana app_url dacă nu există
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'applications' AND column_name = 'app_url'
    ) THEN
        ALTER TABLE applications ADD COLUMN app_url VARCHAR;
        RAISE NOTICE 'Coloana app_url a fost adăugată la tabela applications';
    ELSE
        RAISE NOTICE 'Coloana app_url există deja';
    END IF;
END $$;
