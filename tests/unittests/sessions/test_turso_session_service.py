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

import asyncio
import os
from unittest import mock
from unittest.mock import AsyncMock
from unittest.mock import MagicMock
from unittest.mock import patch

from google.adk.events.event import Event
from google.adk.events.event_actions import EventActions
import pytest


class TestTursoSessionService:
  """Tests for TursoSessionService."""

  @pytest.fixture
  def mock_sqlalchemy_libsql(self):
    """Mock the sqlalchemy-libsql import."""
    with patch.dict('sys.modules', {'sqlalchemy_libsql': MagicMock()}):
      yield

  @pytest.fixture
  def turso_session_service(self, mock_sqlalchemy_libsql):
    """Create a TursoSessionService for testing."""
    with patch('google.adk.sessions.turso_session_service.create_engine'), \
         patch.object(
           type(None), '__init__', lambda *args, **kwargs: None
         ) as mock_parent_init:
      
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      service = TursoSessionService(
          turso_database_url="libsql://test.turso.io",
          auth_token="test_token",
          use_embedded_replica=True,
          local_db_path="test.db",
          sync_on_write=False,
          sync_on_read=False,
      )
      
      # Mock the database engine and other required attributes
      service.db_engine = MagicMock()
      service.database_session_factory = MagicMock()
      
      return service

  def test_init_embedded_replica_mode(self, mock_sqlalchemy_libsql):
    """Test initialization in embedded replica mode."""
    with patch('google.adk.sessions.turso_session_service.create_engine') as mock_create_engine, \
         patch.object(
           type(None), '__init__', lambda *args, **kwargs: None
         ):
      
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      service = TursoSessionService(
          turso_database_url="libsql://test.turso.io",
          auth_token="test_token",
          use_embedded_replica=True,
          local_db_path="test.db",
      )
      
      assert service.use_embedded_replica is True
      assert service.sync_on_write is True
      assert service.sync_on_read is False
      assert service.local_db_path == "test.db"

  def test_init_remote_only_mode(self, mock_sqlalchemy_libsql):
    """Test initialization in remote-only mode."""
    with patch('google.adk.sessions.turso_session_service.create_engine') as mock_create_engine, \
         patch.object(
           type(None), '__init__', lambda *args, **kwargs: None
         ):
      
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      service = TursoSessionService(
          turso_database_url="libsql://test.turso.io",
          auth_token="test_token",
          use_embedded_replica=False,
      )
      
      assert service.use_embedded_replica is False

  def test_init_missing_sqlalchemy_libsql(self):
    """Test initialization without sqlalchemy-libsql installed."""
    with patch.dict('sys.modules', {'sqlalchemy_libsql': None}):
      with pytest.raises(ImportError, match="TursoSessionService requires sqlalchemy-libsql"):
        from google.adk.sessions.turso_session_service import TursoSessionService
        
        TursoSessionService(
            turso_database_url="libsql://test.turso.io",
            auth_token="test_token",
        )

  def test_build_connection_config_embedded(self, turso_session_service):
    """Test connection config building for embedded replica mode."""
    service = turso_session_service
    service.use_embedded_replica = True
    service.local_db_path = "test.db"
    service.turso_database_url = "libsql://test.turso.io"
    service.auth_token = "test_token"
    
    db_url, connect_args = service._build_connection_config()
    
    assert db_url == "sqlite+libsql:///test.db"
    assert connect_args == {
        "auth_token": "test_token",
        "sync_url": "libsql://test.turso.io",
    }

  def test_build_connection_config_remote(self, turso_session_service):
    """Test connection config building for remote-only mode."""
    service = turso_session_service
    service.use_embedded_replica = False
    service.turso_database_url = "libsql://test.turso.io"
    service.auth_token = "test_token"
    
    db_url, connect_args = service._build_connection_config()
    
    assert db_url == "sqlite+libsql://test.turso.io?secure=true"
    assert connect_args == {
        "auth_token": "test_token",
    }

  @pytest.mark.asyncio
  async def test_sync_embedded_replica(self, turso_session_service):
    """Test manual sync in embedded replica mode."""
    service = turso_session_service
    service.use_embedded_replica = True
    
    # Mock the connection and sync method
    mock_raw_conn = MagicMock()
    mock_raw_conn.sync = MagicMock()
    mock_conn = MagicMock()
    mock_conn.connection = mock_raw_conn
    mock_conn.__enter__ = MagicMock(return_value=mock_conn)
    mock_conn.__exit__ = MagicMock(return_value=None)
    
    service.db_engine.connect = MagicMock(return_value=mock_conn)
    
    await service.sync()
    
    mock_raw_conn.sync.assert_called_once()

  @pytest.mark.asyncio
  async def test_sync_remote_only_raises_error(self, turso_session_service):
    """Test that sync raises error in remote-only mode."""
    service = turso_session_service
    service.use_embedded_replica = False
    
    with pytest.raises(ValueError, match="Manual sync is only available in embedded replica mode"):
      await service.sync()

  @pytest.mark.asyncio
  async def test_create_session_with_sync(self, turso_session_service):
    """Test create_session with sync enabled."""
    service = turso_session_service
    service.sync_on_write = True
    service.use_embedded_replica = True
    
    # Mock parent create_session and sync methods
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync, \
         patch('google.adk.sessions.database_session_service.DatabaseSessionService.create_session',
               new_callable=AsyncMock) as mock_parent_create:
      
      from google.adk.sessions.session import Session
      mock_session = Session(
          app_name="test_app",
          user_id="test_user",
          id="test_session",
          state={},
          events=[],
          last_update_time=1234567890,
      )
      mock_parent_create.return_value = mock_session
      
      result = await service.create_session(
          app_name="test_app",
          user_id="test_user",
      )
      
      mock_parent_create.assert_called_once()
      mock_sync.assert_called_once()
      assert result == mock_session

  @pytest.mark.asyncio
  async def test_get_session_with_sync_on_read(self, turso_session_service):
    """Test get_session with sync_on_read enabled."""
    service = turso_session_service
    service.sync_on_read = True
    service.use_embedded_replica = True
    
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync, \
         patch('google.adk.sessions.database_session_service.DatabaseSessionService.get_session',
               new_callable=AsyncMock) as mock_parent_get:
      
      mock_parent_get.return_value = None
      
      result = await service.get_session(
          app_name="test_app",
          user_id="test_user",
          session_id="test_session",
      )
      
      mock_sync.assert_called_once()
      mock_parent_get.assert_called_once()

  @pytest.mark.asyncio
  async def test_append_event_with_sync(self, turso_session_service):
    """Test append_event with sync enabled."""
    service = turso_session_service
    service.sync_on_write = True
    service.use_embedded_replica = True
    
    from google.adk.sessions.session import Session
    mock_session = Session(
        app_name="test_app",
        user_id="test_user", 
        id="test_session",
        state={},
        events=[],
        last_update_time=1234567890,
    )
    
    mock_event = Event(
        id="test_event",
        invocation_id="test_invocation",
        author="user",
        partial=False,
    )
    
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync, \
         patch('google.adk.sessions.database_session_service.DatabaseSessionService.append_event',
               new_callable=AsyncMock) as mock_parent_append:
      
      mock_parent_append.return_value = mock_event
      
      result = await service.append_event(mock_session, mock_event)
      
      mock_parent_append.assert_called_once_with(mock_session, mock_event)
      mock_sync.assert_called_once()
      assert result == mock_event

  @pytest.mark.asyncio
  async def test_append_event_partial_no_sync(self, turso_session_service):
    """Test that partial events don't trigger sync."""
    service = turso_session_service
    service.sync_on_write = True
    service.use_embedded_replica = True
    
    from google.adk.sessions.session import Session
    mock_session = Session(
        app_name="test_app",
        user_id="test_user",
        id="test_session",
        state={},
        events=[],
        last_update_time=1234567890,
    )
    
    mock_event = Event(
        id="test_event",
        invocation_id="test_invocation",
        author="user",
        partial=True,  # Partial event
    )
    
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync, \
         patch('google.adk.sessions.database_session_service.DatabaseSessionService.append_event',
               new_callable=AsyncMock) as mock_parent_append:
      
      mock_parent_append.return_value = mock_event
      
      result = await service.append_event(mock_session, mock_event)
      
      mock_parent_append.assert_called_once_with(mock_session, mock_event)
      mock_sync.assert_not_called()  # Should not sync for partial events

  @pytest.mark.asyncio
  async def test_delete_session_with_sync(self, turso_session_service):
    """Test delete_session with sync enabled."""
    service = turso_session_service
    service.sync_on_write = True
    service.use_embedded_replica = True
    
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync, \
         patch('google.adk.sessions.database_session_service.DatabaseSessionService.delete_session',
               new_callable=AsyncMock) as mock_parent_delete:
      
      await service.delete_session(
          app_name="test_app",
          user_id="test_user",
          session_id="test_session",
      )
      
      mock_parent_delete.assert_called_once()
      mock_sync.assert_called_once()

  def test_start_background_sync_embedded(self, turso_session_service):
    """Test starting background sync in embedded replica mode."""
    service = turso_session_service
    service.use_embedded_replica = True
    
    with patch('asyncio.create_task') as mock_create_task:
      mock_task = MagicMock()
      mock_create_task.return_value = mock_task
      
      result = service.start_background_sync(interval_seconds=30)
      
      mock_create_task.assert_called_once()
      assert result == mock_task

  def test_start_background_sync_remote_only_raises_error(self, turso_session_service):
    """Test that background sync raises error in remote-only mode."""
    service = turso_session_service
    service.use_embedded_replica = False
    
    with pytest.raises(ValueError, match="Background sync is only available in embedded replica mode"):
      service.start_background_sync()

  @patch.dict(os.environ, {
      'TURSO_DATABASE_URL': 'libsql://test.turso.io',
      'TURSO_AUTH_TOKEN': 'test_token'
  })
  def test_from_env_success(self, mock_sqlalchemy_libsql):
    """Test creating service from environment variables."""
    with patch('google.adk.sessions.turso_session_service.create_engine'), \
         patch.object(
           type(None), '__init__', lambda *args, **kwargs: None
         ):
      
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      service = TursoSessionService.from_env(
          use_embedded_replica=True,
          local_db_path="test.db",
      )
      
      assert service.turso_database_url == "libsql://test.turso.io"
      assert service.auth_token == "test_token"
      assert service.use_embedded_replica is True
      assert service.local_db_path == "test.db"

  def test_from_env_missing_url(self, mock_sqlalchemy_libsql):
    """Test from_env raises error when TURSO_DATABASE_URL is missing."""
    with patch.dict(os.environ, {'TURSO_AUTH_TOKEN': 'test_token'}, clear=True):
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      with pytest.raises(ValueError, match="TURSO_DATABASE_URL environment variable is required"):
        TursoSessionService.from_env()

  def test_from_env_missing_token(self, mock_sqlalchemy_libsql):
    """Test from_env raises error when TURSO_AUTH_TOKEN is missing."""
    with patch.dict(os.environ, {'TURSO_DATABASE_URL': 'libsql://test.turso.io'}, clear=True):
      from google.adk.sessions.turso_session_service import TursoSessionService
      
      with pytest.raises(ValueError, match="TURSO_AUTH_TOKEN environment variable is required"):
        TursoSessionService.from_env()

  @pytest.mark.asyncio
  async def test_sync_connection_error(self, turso_session_service):
    """Test sync handles connection errors gracefully."""
    service = turso_session_service
    service.use_embedded_replica = True
    
    # Mock connection to raise an exception
    service.db_engine.connect = MagicMock(side_effect=Exception("Connection failed"))
    
    with pytest.raises(Exception, match="Connection failed"):
      await service.sync()

  @pytest.mark.asyncio 
  async def test_background_sync_task_cancellation(self, turso_session_service):
    """Test that background sync task handles cancellation properly."""
    service = turso_session_service
    service.use_embedded_replica = True
    
    with patch.object(service, 'sync', new_callable=AsyncMock) as mock_sync:
      # Start background sync
      task = service.start_background_sync(interval_seconds=0.1)
      
      # Let it run briefly then cancel
      await asyncio.sleep(0.05)
      task.cancel()
      
      # Wait for cancellation to complete
      with pytest.raises(asyncio.CancelledError):
        await task