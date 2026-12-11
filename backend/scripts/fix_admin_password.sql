-- One-time admin password fix (hash generated + verified in-process).
-- Run once in the Supabase SQL Editor, then delete this file.
UPDATE users SET password_hash = '$2b$12$CKfgc/JEEnuBBVraOeMAguhMiQhNCv5qtnnc0OmmYjXgkOwq5SL86' WHERE email = 'admin@gudgk.edu.pk';
SELECT email, length(password_hash) AS hash_len FROM users WHERE email = 'admin@gudgk.edu.pk';
