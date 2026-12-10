from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import (
    FastAPI, APIRouter, Depends, HTTPException,
    BackgroundTasks, Query, status
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict
from sqlmodel import SQLModel, Field, Session, create_engine, select


# ---------- Configuration ----------
# Demo-only secret. Replace with an environment variable in real applications.
SECRET_KEY = "development-only-change-this-secret-before-deployment"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

password_hasher = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ---------- Database ----------
DATABASE_URL = "sqlite:///./taskflow.db"
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session


# ---------- SQLModel database tables ----------
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str

class Task(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    description: str = ""
    completed: bool = False
    owner_id: int = Field(foreign_key="user.id", index=True)


# ---------- Pydantic request / response schemas ----------
class UserCreate(BaseModel):
    username: str
    password: str

class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str

class TaskCreate(BaseModel):
    title: str
    description: str = ""

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    completed: Optional[bool] = None

class TaskPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    completed: bool
    owner_id: int

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Password and JWT helpers ----------
def hash_password(password: str) -> str:
    return password_hasher.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)

def create_access_token(subject: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": subject, "exp": expires_at}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_session)
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise unauthorized
    except JWTError:
        raise unauthorized

    user = session.exec(
        select(User).where(User.username == username)
    ).first()

    if user is None:
        raise unauthorized
    return user


# ---------- FastAPI application ----------
app = FastAPI(
    title="TaskFlow API",
    description="Day 3 FDE training project: FastAPI, SQLModel, JWT and Pytest",
    version="1.0.0"
)

# Demo CORS policy. Restrict allow_origins in a real deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.middleware("http")
async def add_process_time_header(request, call_next):
    import time
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = str(time.perf_counter() - started)
    return response


# ---------- Routers ----------
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
tasks_router = APIRouter(prefix="/tasks", tags=["Tasks"])


@auth_router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    payload: UserCreate,
    session: Session = Depends(get_session)
):
    existing_user = session.exec(
        select(User).where(User.username == payload.username)
    ).first()

    if existing_user:
        raise HTTPException(status_code=409, detail="Username already exists")

    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password)
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@auth_router.post("/login", response_model=TokenResponse)
def login(
    payload: UserCreate,
    session: Session = Depends(get_session)
):
    user = session.exec(
        select(User).where(User.username == payload.username)
    ).first()

    if user is None or not verify_password(
        payload.password, user.hashed_password
    ):
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    return TokenResponse(access_token=create_access_token(user.username))


@tasks_router.post(
    "/",
    response_model=TaskPublic,
    status_code=status.HTTP_201_CREATED
)
def create_task(
    payload: TaskCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    task = Task(
        title=payload.title,
        description=payload.description,
        owner_id=current_user.id
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@tasks_router.get("/", response_model=list[TaskPublic])
def list_tasks(
    completed: Optional[bool] = None,
    limit: int = Query(default=10, ge=1, le=100),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    statement = select(Task).where(Task.owner_id == current_user.id)
    if completed is not None:
        statement = statement.where(Task.completed == completed)
    statement = statement.limit(limit)
    return session.exec(statement).all()


@tasks_router.get("/{task_id}", response_model=TaskPublic)
def get_task(
    task_id: int,  # path parameter
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    task = session.get(Task, task_id)
    if task is None or task.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@tasks_router.patch("/{task_id}", response_model=TaskPublic)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    task = session.get(Task, task_id)
    if task is None or task.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Task not found")

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(task, field_name, value)

    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@tasks_router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    task = session.get(Task, task_id)
    if task is None or task.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Task not found")
    session.delete(task)
    session.commit()
    return None


def write_background_log(message: str):
    with open("taskflow_background.log", "a", encoding="utf-8") as log_file:
        log_file.write(message + "\n")


@tasks_router.post("/background")
def schedule_background_task(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    background_tasks.add_task(
        write_background_log,
        f"Background task requested by {current_user.username}"
    )
    return {"message": "Background task scheduled"}


@app.get("/")
async def root():
    """Simple async endpoint."""
    return {"message": "TaskFlow API is running"}


app.include_router(auth_router)
app.include_router(tasks_router)

# Create tables when the module is imported / app starts.
create_db_and_tables()
