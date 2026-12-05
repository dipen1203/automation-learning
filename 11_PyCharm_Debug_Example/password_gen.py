import string
import random

def password_generator(length=8):
    chars = string.ascii_letters + string.digits
    password = ''.join(random.choices(chars, k=length))
    return password

if __name__ == "__main__":
    print(password_generator())
