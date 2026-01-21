"""
Intelligence gRPC Service

This module provides a gRPC interface for the Shared Intelligence Service,
allowing all AAS components (Merlin, Maelstrom, plugins, etc.) to access
intelligence capabilities through a standardized protocol.
"""

import asyncio
import json
import grpc
from concurrent import futures
from typing import Dict, Any, Optional
from loguru import logger

from core.shared_intelligence_service import (
    get_shared_intelligence_service,
    IntelligenceRequest,
    create_intelligence_request
)


class IntelligenceServicer:
    """gRPC servicer for intelligence requests."""

    def __init__(self):
        self.intelligence_service = get_shared_intelligence_service()

    async def GetContextualIntelligence(self, request, context):
        """Get contextual intelligence (system resources, cloud services, etc.)."""
        try:
            # Parse request parameters
            parameters = {
                "action": "get_context",
                "include_opportunities": getattr(request, 'include_opportunities', True)
            }
            
            # Create intelligence request
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="contextual",
                parameters=parameters
            )
            
            # Process request
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            
            # Return gRPC response
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"GetContextualIntelligence failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def GetSmartRecommendations(self, request, context):
        """Get smart recommendations based on context."""
        try:
            parameters = {
                "context": getattr(request, 'context', None)
            }
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="recommendations",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"GetSmartRecommendations failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def GetOptimizationOpportunities(self, request, context):
        """Get optimization opportunities."""
        try:
            parameters = {}
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="optimization",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"GetOptimizationOpportunities failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def RequestTaskRouting(self, request, context):
        """Request intelligent task routing."""
        try:
            parameters = {
                "action": getattr(request, 'action', 'claim_intelligent'),
                "requesting_agent": getattr(request, 'requesting_agent', 'unknown'),
                "task_id": getattr(request, 'task_id', None)
            }
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="task_routing",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"RequestTaskRouting failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def RequestPluginCollaboration(self, request, context):
        """Request plugin collaboration through the mesh."""
        try:
            parameters = {
                "action": getattr(request, 'action', 'discover_plugins'),
                "capability": getattr(request, 'capability', None),
                "requesting_plugin": getattr(request, 'requesting_plugin', None),
                "capability_needed": getattr(request, 'capability_needed', None),
                "context": json.loads(getattr(request, 'context_json', '{}'))
            }
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="plugin_collaboration",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"RequestPluginCollaboration failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def GetBatchOptimization(self, request, context):
        """Get batch processing optimization."""
        try:
            parameters = {
                "action": getattr(request, 'action', 'optimization_insights'),
                "tasks": json.loads(getattr(request, 'tasks_json', '[]')),
                "strategy": getattr(request, 'strategy', 'adaptive')
            }
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'unknown'),
                service_type="batch_optimization",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"GetBatchOptimization failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def HealthCheck(self, request, context):
        """Health check for the intelligence service."""
        try:
            parameters = {}
            
            intel_request = await create_intelligence_request(
                component=getattr(request, 'component', 'health_checker'),
                service_type="health_check",
                parameters=parameters
            )
            
            response = await self.intelligence_service.process_intelligence_request(intel_request)
            return self._create_grpc_response(response)
            
        except Exception as e:
            logger.error(f"HealthCheck failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return None

    async def SubscribeToUpdates(self, request, context):
        """Subscribe to intelligence updates (streaming)."""
        component_id = getattr(request, 'component', 'unknown')
        
        try:
            # Subscribe component
            self.intelligence_service.subscribe_component(component_id)
            
            # Keep connection alive and send updates
            while True:
                # In a real implementation, this would yield actual updates
                # For now, we'll send periodic health updates
                await asyncio.sleep(30)  # Send update every 30 seconds
                
                health_request = await create_intelligence_request(
                    component=component_id,
                    service_type="health_check",
                    parameters={}
                )
                
                health_response = await self.intelligence_service.process_intelligence_request(health_request)
                yield self._create_grpc_response(health_response)
                
        except Exception as e:
            logger.error(f"SubscribeToUpdates failed: {e}")
        finally:
            # Unsubscribe on disconnect
            self.intelligence_service.unsubscribe_component(component_id)

    def _create_grpc_response(self, intelligence_response):
        """Create a gRPC response from an intelligence response."""
        # This would normally create a proper protobuf response
        # For now, we'll return a simple dict-like object
        class GRPCResponse:
            def __init__(self, success, data, error=None, cached=False):
                self.success = success
                self.data_json = json.dumps(data)
                self.error = error
                self.cached = cached
                self.timestamp = intelligence_response.timestamp.isoformat()
        
        return GRPCResponse(
            success=intelligence_response.success,
            data=intelligence_response.data,
            error=intelligence_response.error,
            cached=intelligence_response.cached
        )


class IntelligenceGRPCServer:
    """gRPC server for intelligence services."""

    def __init__(self, port: int = 50053):
        self.port = port
        self.server = None
        self.servicer = IntelligenceServicer()

    async def start(self):
        """Start the gRPC server."""
        self.server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
        
        # Add servicer to server
        # Note: In a real implementation, this would use generated protobuf stubs
        # For now, we'll create a simple service registration
        
        listen_addr = f'[::]:{self.port}'
        self.server.add_insecure_port(listen_addr)
        
        logger.info(f"🧠 Intelligence gRPC server starting on {listen_addr}")
        await self.server.start()
        
        try:
            await self.server.wait_for_termination()
        except KeyboardInterrupt:
            logger.info("🧠 Intelligence gRPC server shutting down...")
            await self.stop()

    async def stop(self):
        """Stop the gRPC server."""
        if self.server:
            await self.server.stop(grace=5)
            logger.info("🧠 Intelligence gRPC server stopped")


# Simple HTTP/REST interface for components that prefer REST over gRPC
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict


class IntelligenceRequestModel(BaseModel):
    component: str
    service_type: str
    parameters: Dict[str, Any]


class IntelligenceResponseModel(BaseModel):
    success: bool
    data: Dict[str, Any]
    error: Optional[str] = None
    cached: bool = False
    timestamp: str


def create_intelligence_rest_api() -> FastAPI:
    """Create a REST API for intelligence services."""
    app = FastAPI(title="AAS Shared Intelligence API", version="1.0.0")
    
    intelligence_service = get_shared_intelligence_service()

    @app.post("/intelligence/request", response_model=IntelligenceResponseModel)
    async def process_intelligence_request(request: IntelligenceRequestModel):
        """Process an intelligence request via REST."""
        try:
            intel_request = await create_intelligence_request(
                component=request.component,
                service_type=request.service_type,
                parameters=request.parameters
            )
            
            response = await intelligence_service.process_intelligence_request(intel_request)
            
            return IntelligenceResponseModel(
                success=response.success,
                data=response.data,
                error=response.error,
                cached=response.cached,
                timestamp=response.timestamp.isoformat()
            )
            
        except Exception as e:
            logger.error(f"REST intelligence request failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/contextual")
    async def get_contextual_intelligence(
        component: str = "rest_client",
        include_opportunities: bool = True
    ):
        """Get contextual intelligence via REST."""
        request = IntelligenceRequestModel(
            component=component,
            service_type="contextual",
            parameters={
                "action": "get_context",
                "include_opportunities": include_opportunities
            }
        )
        return await process_intelligence_request(request)

    @app.get("/intelligence/recommendations")
    async def get_smart_recommendations(
        component: str = "rest_client",
        context: Optional[str] = None
    ):
        """Get smart recommendations via REST."""
        request = IntelligenceRequestModel(
            component=component,
            service_type="recommendations",
            parameters={"context": context}
        )
        return await process_intelligence_request(request)

    @app.get("/intelligence/optimization")
    async def get_optimization_opportunities(component: str = "rest_client"):
        """Get optimization opportunities via REST."""
        request = IntelligenceRequestModel(
            component=component,
            service_type="optimization",
            parameters={}
        )
        return await process_intelligence_request(request)

    @app.get("/intelligence/health")
    async def health_check(component: str = "rest_client"):
        """Health check via REST."""
        request = IntelligenceRequestModel(
            component=component,
            service_type="health_check",
            parameters={}
        )
        return await process_intelligence_request(request)

    @app.get("/intelligence/stats")
    async def get_service_statistics():
        """Get service statistics."""
        return intelligence_service.get_service_statistics()

    return app


# Convenience functions for common operations
async def get_contextual_intelligence_for_component(component: str) -> Dict[str, Any]:
    """Get contextual intelligence for a specific component."""
    service = get_shared_intelligence_service()
    request = await create_intelligence_request(
        component=component,
        service_type="contextual",
        parameters={"action": "get_context", "include_opportunities": True}
    )
    response = await service.process_intelligence_request(request)
    return response.data


async def get_recommendations_for_component(component: str, context: Optional[str] = None) -> List[str]:
    """Get recommendations for a specific component."""
    service = get_shared_intelligence_service()
    request = await create_intelligence_request(
        component=component,
        service_type="recommendations",
        parameters={"context": context}
    )
    response = await service.process_intelligence_request(request)
    return response.data.get("general_recommendations", []) + response.data.get("component_recommendations", [])


async def request_intelligent_task_routing(component: str, requesting_agent: str, task_id: Optional[str] = None) -> Dict[str, Any]:
    """Request intelligent task routing for a component."""
    service = get_shared_intelligence_service()
    request = await create_intelligence_request(
        component=component,
        service_type="task_routing",
        parameters={
            "action": "claim_intelligent",
            "requesting_agent": requesting_agent,
            "task_id": task_id
        }
    )
    response = await service.process_intelligence_request(request)
    return response.data