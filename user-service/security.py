import bcrypt

def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    #gensalt() generates a new salt for each password, ensuring that even if two users have the same password, their hashed passwords will be different.
    