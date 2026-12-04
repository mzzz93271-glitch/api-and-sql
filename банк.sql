-- Таблица пользователей
CREATE TABLE users (
    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    phone VARCHAR(50) NOT NULL,
    email VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица счетов
CREATE TABLE accounts (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE, 
    balance NUMERIC(15, 2) NOT NULL DEFAULT 0.00,
    currency VARCHAR(3) NOT NULL DEFAULT 'RUB',
    account_type VARCHAR(20) NOT NULL DEFAULT 'debit',
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed', 'frozen'))
);

-- Таблица транзакций
CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    from_account_id INT REFERENCES accounts(id),
    to_account_id INT NOT NULL REFERENCES accounts(id),
    amount NUMERIC(15, 2) NOT NULL,
    transaction_type VARCHAR(50),
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Тестовые данные (пользователи)
INSERT INTO users (full_name, phone, email, password_hash) VALUES 
('Иван Иванов', '+79001112233', 'ivan@mail.ru', 'hash1'),
('Мария Петрова', '+79004445566', 'maria@mail.ru', 'hash2'),
('Мартыненко Евгений', '+79005555566', 'ggg@mail.ru', 'hash3');

-- Тестовые данные (счета)
INSERT INTO accounts (user_id, balance, currency, account_type) VALUES 
(1, 5000.00, 'RUB', 'debit'),
(2, 100.00, 'USD', 'debit'),
(3, 6767.00, 'RUB', 'debit');
