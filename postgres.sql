CREATE EXTENSION IF NOT EXISTS citext;
CREATE TABLE IF NOT EXISTS books(isbn TEXT PRIMARY KEY,title TEXT,author TEXT,publisher TEXT,edition TEXT,subject TEXT,topics TEXT,rowid BIGSERIAL);
    CREATE TABLE IF NOT EXISTS copies(isbn TEXT REFERENCES books(isbn) DEFERRABLE,number INTEGER,available INTEGER CHECK(available IN (0,1)),PRIMARY KEY(isbn,number));
CREATE TABLE IF NOT EXISTS initialized (id INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS faculty_requests(
        request_id BIGSERIAL PRIMARY KEY,
        id CITEXT UNIQUE NOT NULL,name TEXT NOT NULL,department TEXT NOT NULL,
        password_hash TEXT NOT NULL, submitted TEXT DEFAULT (CURRENT_TIMESTAMP::text));
CREATE TABLE IF NOT EXISTS users(
        id CITEXT PRIMARY KEY, name TEXT NOT NULL, department TEXT NOT NULL,
        role TEXT CHECK(role IN ('student','faculty','admin')), password_hash TEXT NOT NULL, rowid BIGSERIAL);
CREATE TABLE IF NOT EXISTS loans(
        id BIGSERIAL PRIMARY KEY, isbn TEXT NOT NULL, number INTEGER NOT NULL,
        title TEXT NOT NULL, borrower CITEXT NOT NULL REFERENCES users(id),
        issued TEXT NOT NULL, due TEXT NOT NULL, returned TEXT,
        issued_by CITEXT NOT NULL REFERENCES users(id), returned_by CITEXT REFERENCES users(id));
    CREATE UNIQUE INDEX IF NOT EXISTS one_open_loan ON loans(isbn,number) WHERE returned IS NULL;
    CREATE INDEX IF NOT EXISTS by_member ON loans(borrower,returned);
CREATE TABLE IF NOT EXISTS access_state(
        id CITEXT PRIMARY KEY, blocked INTEGER DEFAULT 0, version INTEGER DEFAULT 0);
CREATE OR REPLACE VIEW enabled_users AS
        SELECT u.*,coalesce(s.version,0) version FROM users u LEFT JOIN access_state s ON s.id=u.id
        WHERE coalesce(s.blocked,0)=0;
CREATE TABLE IF NOT EXISTS storage_keys(
        id CITEXT PRIMARY KEY, generation TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS past_loans(
        isbn TEXT, title TEXT,number INTEGER, issued TEXT,due TEXT,returned TEXT,role TEXT);
