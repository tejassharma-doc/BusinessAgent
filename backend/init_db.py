import sys
sys.path.append('/home/ubuntu/BusinessAgent/backend')

from app.models import Base
from app.database import engine

def init_db():
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")

if __name__ == "__main__":
    init_db()
