-- Migrare pentru adăugarea coloanelor lipsă în baza de date de producție
-- Rulează acest script pe serverul de producție

-- 1. Adaugă coloane GDPR în tabela users (dacă nu există)
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='users' AND column_name='gdpr_accepted') THEN
        ALTER TABLE users ADD COLUMN gdpr_accepted BOOLEAN DEFAULT FALSE;
        RAISE NOTICE 'Coloana gdpr_accepted a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana gdpr_accepted există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='users' AND column_name='gdpr_accepted_date') THEN
        ALTER TABLE users ADD COLUMN gdpr_accepted_date TIMESTAMP;
        RAISE NOTICE 'Coloana gdpr_accepted_date a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana gdpr_accepted_date există deja';
    END IF;
END $$;

-- 2. Adaugă coloane pentru reopen request în tabela tickets (dacă nu există)
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_requested') THEN
        ALTER TABLE tickets ADD COLUMN reopen_requested BOOLEAN DEFAULT FALSE;
        RAISE NOTICE 'Coloana reopen_requested a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_requested există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_request_reason') THEN
        ALTER TABLE tickets ADD COLUMN reopen_request_reason TEXT;
        RAISE NOTICE 'Coloana reopen_request_reason a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_request_reason există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_request_date') THEN
        ALTER TABLE tickets ADD COLUMN reopen_request_date TIMESTAMP;
        RAISE NOTICE 'Coloana reopen_request_date a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_request_date există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_rejected') THEN
        ALTER TABLE tickets ADD COLUMN reopen_rejected BOOLEAN DEFAULT FALSE;
        RAISE NOTICE 'Coloana reopen_rejected a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_rejected există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_rejected_reason') THEN
        ALTER TABLE tickets ADD COLUMN reopen_rejected_reason TEXT;
        RAISE NOTICE 'Coloana reopen_rejected_reason a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_rejected_reason există deja';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='tickets' AND column_name='reopen_rejected_date') THEN
        ALTER TABLE tickets ADD COLUMN reopen_rejected_date TIMESTAMP;
        RAISE NOTICE 'Coloana reopen_rejected_date a fost adăugată';
    ELSE
        RAISE NOTICE 'Coloana reopen_rejected_date există deja';
    END IF;
END $$;

-- 3. Actualizează utilizatorii existenți să aibă GDPR acceptat implicit
UPDATE users SET gdpr_accepted = TRUE, gdpr_accepted_date = NOW() WHERE gdpr_accepted IS NULL OR gdpr_accepted = FALSE;

-- 4. Verificare finală
SELECT 'Verificare coloane users:' AS status;
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'users' 
  AND column_name IN ('gdpr_accepted', 'gdpr_accepted_date')
ORDER BY column_name;

SELECT 'Verificare coloane tickets:' AS status;
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'tickets' 
  AND column_name LIKE 'reopen%'
ORDER BY column_name;
