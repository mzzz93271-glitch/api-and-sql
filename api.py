from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import DictCursor
from passlib.context import CryptContext
import os
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

app = FastAPI(title="🏦 Bank API", description="API для управления счетами и переводами")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_db_connection():
    # Берем переменные из .env. Если их нет - будет None.
    db_pass = os.getenv("DB_PASSWORD")
    
    # Если пароля нет в .env, программа не запустится 
    if not db_pass:
        raise ValueError("Критическая ошибка: Пароль от БД не найден в файле .env! Создайте .env и укажите DB_PASSWORD.")

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        user=os.getenv("DB_USER", "postgres"),
        password=db_pass, 
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "банк") 
    )
#Схемы запросов
class UserCreate(BaseModel):
    full_name: str
    phone: str
    email: str
    password: str

class AccountCreate(BaseModel):
    user_id: int
    currency: str = "RUB"
    account_type: str = "debit"

class TransferRequest(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: float

#ЭНДПОИНТЫ 

# 1. Список пользователей
@app.get("/users", summary="Получить всех пользователей")
def get_users():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=DictCursor)
        cursor.execute("SELECT id, full_name, email, phone FROM users")
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return users
    except Exception as e:
        return {"Ошибка_API": str(e)}

# 2. Регистрация
@app.post("/register", summary="Зарегистрировать нового клиента")
def register_user(user: UserCreate):
    hashed_password = pwd_context.hash(user.password)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (full_name, phone, email, password_hash) VALUES (%s, %s, %s, %s) RETURNING id",
            (user.full_name, user.phone, user.email, hashed_password)
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        return {"message": "Пользователь создан", "user_id": new_id}
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 3. Создание счета
@app.post("/accounts", summary="Открыть новый счет")
def create_account(account: AccountCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO accounts (user_id, currency, account_type, balance) VALUES (%s, %s, %s, 0.00) RETURNING id",
            (account.user_id, account.currency, account.account_type)
        )
        new_acc_id = cursor.fetchone()[0]
        conn.commit()
        return {"message": "Счет создан", "account_id": new_acc_id}
    except psycopg2.errors.ForeignKeyViolation:
        conn.rollback()
        raise HTTPException(status_code=400, detail="Пользователя с таким ID не существует")
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 4. Перевод денег
@app.post("/transfer", summary="Сделать перевод между счетами")
def make_transfer(transfer: TransferRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Проверка счетов
        cursor.execute("SELECT id, balance, currency FROM accounts WHERE id = %s", (transfer.from_account_id,))
        from_acc = cursor.fetchone()
        cursor.execute("SELECT id, currency FROM accounts WHERE id = %s", (transfer.to_account_id,))
        to_acc = cursor.fetchone()

        if not from_acc or not to_acc:
            raise HTTPException(status_code=404, detail="Один из счетов не найден")
        if from_acc[2] != to_acc[1]:
            raise HTTPException(status_code=400, detail="Валюты счетов не совпадают")
        if float(from_acc[1]) < transfer.amount:
            raise HTTPException(status_code=400, detail="Недостаточно средств")

        # Транзакция
        cursor.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s", (transfer.amount, transfer.from_account_id))
        cursor.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s", (transfer.amount, transfer.to_account_id))
        cursor.execute(
            "INSERT INTO transactions (from_account_id, to_account_id, amount, transaction_type, status) VALUES (%s, %s, %s, 'transfer', 'success')",
            (transfer.from_account_id, transfer.to_account_id, transfer.amount)
        )
        conn.commit()
        return {"message": f"Перевод {transfer.amount} выполнен успешно"}
    except HTTPException as he:
        conn.rollback()
        raise he
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 5.История транзакций
@app.get("/transactions", summary="История всех переводов")
def get_transactions():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=DictCursor)
    try:
        # Делаем JOIN, чтобы показать не только ID счетов, но и имена владельцев
        query = """
            SELECT 
                t.id AS transaction_id,
                u1.full_name AS sender,
                u2.full_name AS receiver,
                t.amount,
                a1.currency,
                t.status,
                t.created_at
            FROM transactions t
            JOIN accounts a1 ON t.from_account_id = a1.id
            JOIN accounts a2 ON t.to_account_id = a2.id
            JOIN users u1 ON a1.user_id = u1.id
            JOIN users u2 ON a2.user_id = u2.id
            ORDER BY t.created_at DESC
        """
        cursor.execute(query)
        transactions = cursor.fetchall()
        return transactions
    except Exception as e:
        return {"Ошибка_API": str(e)}
    finally:
        cursor.close()
        conn.close()