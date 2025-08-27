# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from __future__ import annotations

import asyncio
import json
import logging
import os
import pickle
from typing import Any
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy import Column
from sqlalchemy import DateTime
from sqlalchemy import ForeignKeyConstraint
from sqlalchemy import String
from sqlalchemy import Text
from sqlalchemy import Boolean
from sqlalchemy.engine import Engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from typing_extensions import override

from ..events.event import Event
from .database_session_service import DatabaseSessionService, DynamicJSON, PreciseTimestamp, StorageSession
from .session import Session

logger = logging.getLogger("google_adk." + __name__)


class LibSQLCompatibleActionsType(TypeDecorator):
  """A JSON-compatible type for storing EventActions in libSQL.
  
  This type serializes EventActions objects as JSON instead of using pickle,
  which is compatible with libSQL's capabilities.
  """
  
  impl = DynamicJSON
  cache_ok = True
  
  def process_bind_param(self, value, dialect):
    if value is not None:
      # Convert EventActions to a serializable format
      if hasattr(value, 'model_dump'):
        # Pydantic model - serialize to dict
        return value.model_dump(exclude_none=True, mode="json")
      elif hasattr(value, '__dict__'):
        # Regular object - convert to dict
        return {k: v for k, v in value.__dict__.items() if not k.startswith('_')}
      else:
        # Already serializable
        return value
    return value
  
  def process_result_value(self, value, dialect):
    if value is not None:
      # For libSQL, we get back the JSON data as dict
      # The calling code will handle EventActions reconstruction
      return value
    return value


class TursoSessionService(DatabaseSessionService):
  """A session service that uses Turso's libSQL with embedded replicas.
  
  This service extends DatabaseSessionService to provide Turso-specific features:
  - Embedded replicas for ultra-fast local reads
  - Automatic or manual synchronization with remote Turso database
  - Support for both embedded replica and remote-only modes
  
  Requires sqlalchemy-libsql package and currently only supports Linux/macOS.
  """

  def __init__(
      self,
      turso_database_url: str,
      auth_token: str,
      *,
      use_embedded_replica: bool = True,
      local_db_path: str = "sessions.db",
      sync_on_write: bool = True,
      sync_on_read: bool = False,
      **kwargs: Any,
  ):
    """Initializes the Turso session service.
    
    Args:
      turso_database_url: The Turso database URL (e.g., "libsql://your-db.turso.io")
      auth_token: Authentication token for Turso database
      use_embedded_replica: Whether to use embedded replica mode (default: True)
      local_db_path: Path for local embedded replica database (default: "sessions.db")
      sync_on_write: Whether to sync after write operations (default: True)
      sync_on_read: Whether to sync before read operations (default: False)
      **kwargs: Additional arguments passed to SQLAlchemy create_engine
    
    Raises:
      ValueError: If invalid configuration or missing dependencies
      ImportError: If sqlalchemy-libsql is not installed
    """
    try:
      import sqlalchemy_libsql  # noqa: F401
    except ImportError as e:
      raise ImportError(
          "TursoSessionService requires sqlalchemy-libsql. "
          "Install it with: pip install sqlalchemy-libsql"
      ) from e

    self.turso_database_url = turso_database_url
    self.auth_token = auth_token
    self.use_embedded_replica = use_embedded_replica
    self.local_db_path = local_db_path
    self.sync_on_write = sync_on_write
    self.sync_on_read = sync_on_read
    
    # Build the connection string and arguments
    db_url, connect_args = self._build_connection_config()
    
    # Patch the database schema for libSQL compatibility before initialization
    self._patch_schema_for_libsql()
    
    # Initialize the parent DatabaseSessionService
    try:
      super().__init__(db_url, connect_args=connect_args, **kwargs)
    except Exception as e:
      raise ValueError(
          f"Failed to initialize Turso session service: {e}"
      ) from e
    
    logger.info(
        f"Initialized TursoSessionService with "
        f"embedded_replica={use_embedded_replica}, "
        f"sync_on_write={sync_on_write}, "
        f"sync_on_read={sync_on_read}"
    )

  def _build_connection_config(self) -> tuple[str, dict[str, Any]]:
    """Builds the connection string and arguments for Turso.
    
    Returns:
      Tuple of (connection_string, connect_args)
    """
    if self.use_embedded_replica:
      # Embedded replica mode: local SQLite file with remote sync
      db_url = f"sqlite+libsql:///{self.local_db_path}"
      connect_args = {
          "auth_token": self.auth_token,
          "sync_url": self.turso_database_url,
      }
    else:
      # Remote-only mode: direct connection to Turso
      db_url = f"sqlite+{self.turso_database_url}?secure=true"
      connect_args = {
          "auth_token": self.auth_token,
      }
    
    return db_url, connect_args

  def _patch_schema_for_libsql(self) -> None:
    """Patch the database schema to be compatible with libSQL.
    
    This replaces the problematic DynamicPickleType with JSON serialization
    for the actions column in StorageEvent table.
    """
    from .database_session_service import StorageEvent
    
    # Get the StorageEvent table
    if hasattr(StorageEvent, '__table__'):
      # Replace the actions column type with JSON-compatible type
      actions_column = StorageEvent.__table__.c.actions
      if actions_column is not None:
        # Replace the type with our LibSQL-compatible type
        actions_column.type = LibSQLCompatibleActionsType()
        logger.debug("Patched StorageEvent.actions column for libSQL compatibility")

  def _reconstruct_event_actions(self, actions_data: Any):
    """Reconstruct EventActions from serialized data.
    
    Args:
      actions_data: Serialized actions data (dict or EventActions)
      
    Returns:
      EventActions instance or the original data if reconstruction fails
    """
    if actions_data is None:
      return None
      
    if hasattr(actions_data, 'model_dump'):
      # Already an EventActions instance
      return actions_data
      
    if isinstance(actions_data, dict):
      # Try to reconstruct EventActions from dict
      try:
        from ..events.event_actions import EventActions
        return EventActions.model_validate(actions_data)
      except Exception as e:
        logger.debug(f"Failed to reconstruct EventActions: {e}")
        # Return as dict if reconstruction fails
        return actions_data
    
    return actions_data

  @override
  async def get_session(
      self,
      *,
      app_name: str,
      user_id: str,
      session_id: str,
      config: Optional[Any] = None,
  ) -> Optional[Session]:
    """Gets a session with optional sync before read and proper EventActions reconstruction."""
    if self.sync_on_read:
      await self.sync()
    
    session = await super().get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        config=config,
    )
    
    # Reconstruct EventActions in events
    if session and session.events:
      for event in session.events:
        if event.actions:
          event.actions = self._reconstruct_event_actions(event.actions)
    
    return session

  async def sync(self) -> None:
    """Manually synchronizes the embedded replica with the remote database.
    
    This method is only available in embedded replica mode.
    
    Raises:
      ValueError: If not using embedded replica mode
      Exception: If sync operation fails
    """
    if not self.use_embedded_replica:
      raise ValueError(
          "Manual sync is only available in embedded replica mode"
      )
    
    try:
      # Get a raw connection from the engine to access sync method
      with self.db_engine.connect() as conn:
        raw_conn = conn.connection
        if hasattr(raw_conn, 'sync'):
          raw_conn.sync()
          logger.debug("Successfully synced embedded replica with remote database")
        else:
          logger.warning("Sync method not available on connection")
    except Exception as e:
      logger.error(f"Failed to sync embedded replica: {e}")
      raise

  @override
  async def create_session(
      self,
      *,
      app_name: str,
      user_id: str,
      state: Optional[dict[str, Any]] = None,
      session_id: Optional[str] = None,
  ) -> Session:
    """Creates a new session with optional sync."""
    session = await super().create_session(
        app_name=app_name,
        user_id=user_id,
        state=state,
        session_id=session_id,
    )
    
    if self.sync_on_write:
      await self.sync()
    
    return session

  @override
  async def get_session(
      self,
      *,
      app_name: str,
      user_id: str,
      session_id: str,
      config: Optional[Any] = None,
  ) -> Optional[Session]:
    """Gets a session with optional sync before read."""
    if self.sync_on_read:
      await self.sync()
    
    return await super().get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        config=config,
    )

  @override
  async def append_event(self, session: Session, event: Event) -> Event:
    """Appends an event to a session with optional sync."""
    result = await super().append_event(session, event)
    
    if self.sync_on_write and not event.partial:
      await self.sync()
    
    return result

  @override
  async def delete_session(
      self, *, app_name: str, user_id: str, session_id: str
  ) -> None:
    """Deletes a session with optional sync."""
    await super().delete_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )
    
    if self.sync_on_write:
      await self.sync()

  def start_background_sync(self, interval_seconds: int = 60) -> asyncio.Task:
    """Starts a background task for periodic synchronization.
    
    Args:
      interval_seconds: Sync interval in seconds (default: 60)
    
    Returns:
      The asyncio Task for the background sync
    
    Raises:
      ValueError: If not using embedded replica mode
    """
    if not self.use_embedded_replica:
      raise ValueError(
          "Background sync is only available in embedded replica mode"
      )
    
    async def _background_sync():
      while True:
        try:
          await asyncio.sleep(interval_seconds)
          await self.sync()
        except asyncio.CancelledError:
          logger.info("Background sync task cancelled")
          break
        except Exception as e:
          logger.error(f"Background sync failed: {e}")
    
    task = asyncio.create_task(_background_sync())
    logger.info(f"Started background sync with interval {interval_seconds}s")
    return task

  @classmethod
  def from_env(
      cls,
      *,
      use_embedded_replica: bool = True,
      local_db_path: str = "sessions.db",
      sync_on_write: bool = True,
      sync_on_read: bool = False,
      **kwargs: Any,
  ) -> TursoSessionService:
    """Creates a TursoSessionService from environment variables.
    
    Expected environment variables:
    - TURSO_DATABASE_URL: The Turso database URL
    - TURSO_AUTH_TOKEN: The authentication token
    
    Args:
      use_embedded_replica: Whether to use embedded replica mode
      local_db_path: Path for local database file
      sync_on_write: Whether to sync after writes
      sync_on_read: Whether to sync before reads
      **kwargs: Additional arguments for the service
    
    Returns:
      Configured TursoSessionService instance
    
    Raises:
      ValueError: If required environment variables are missing
    """
    turso_database_url = os.getenv("TURSO_DATABASE_URL")
    auth_token = os.getenv("TURSO_AUTH_TOKEN")
    
    if not turso_database_url:
      raise ValueError("TURSO_DATABASE_URL environment variable is required")
    
    if not auth_token:
      raise ValueError("TURSO_AUTH_TOKEN environment variable is required")
    
    return cls(
        turso_database_url=turso_database_url,
        auth_token=auth_token,
        use_embedded_replica=use_embedded_replica,
        local_db_path=local_db_path,
        sync_on_write=sync_on_write,
        sync_on_read=sync_on_read,
        **kwargs,
    )