from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models import ConfigurationItem, AssetStatus, Ticket
from datetime import datetime, timezone
import uuid

class AssetService:
    """Inventory - Asset/Configuration Item Management"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def createAsset(self, dto: dict) -> ConfigurationItem:
        """Creeaza un asset nou"""
        asset = ConfigurationItem(
            id=str(uuid.uuid4()),
            asset_tag=dto['asset_tag'],
            name=dto['name'],
            description=dto.get('description'),
            location=dto.get('location'),
            status=dto.get('status', AssetStatus.ACTIVE),
            owner_id=dto.get('owner_id'),
            category=dto.get('category'),
            manufacturer=dto.get('manufacturer'),
            model=dto.get('model'),
            serial_number=dto.get('serial_number'),
            purchase_date=dto.get('purchase_date'),
            warranty_expiry=dto.get('warranty_expiry')
        )
        
        self.db.add(asset)
        await self.db.commit()
        await self.db.refresh(asset)
        return asset
    
    async def getAssetByTag(self, asset_tag: str) -> Optional[ConfigurationItem]:
        """Obtine asset dupa tag"""
        result = await self.db.execute(
            select(ConfigurationItem).where(ConfigurationItem.asset_tag == asset_tag)
        )
        return result.scalar_one_or_none()
    
    async def getAssetById(self, asset_id: str) -> Optional[ConfigurationItem]:
        """Obtine asset dupa ID"""
        result = await self.db.execute(
            select(ConfigurationItem).where(ConfigurationItem.id == asset_id)
        )
        return result.scalar_one_or_none()
    
    async def updateAssetStatus(self, asset_id: str, status: AssetStatus) -> None:
        """Actualizeaza statusul asset-ului"""
        asset = await self.getAssetById(asset_id)
        if asset:
            asset.status = status
            asset.updated_date = datetime.utcnow()
            await self.db.commit()
    
    async def linkAssetToTicket(self, ticket_id: str, asset_id: str) -> None:
        """Asociaza un asset cu un tichet"""
        # Get ticket and asset
        ticket = await self._getTicketById(ticket_id)
        asset = await self.getAssetById(asset_id)
        
        if ticket and asset:
            # Add asset to ticket's affected_assets relationship
            if asset not in ticket.affected_assets:
                ticket.affected_assets.append(asset)
                await self.db.commit()
    
    async def getAssetsByUser(self, user_id: str) -> List[ConfigurationItem]:
        """Obtine toate asset-urile unui utilizator"""
        result = await self.db.execute(
            select(ConfigurationItem).where(ConfigurationItem.owner_id == user_id)
        )
        return result.scalars().all()
    
    async def getTicketHistoryForAsset(self, asset_id: str) -> List[Ticket]:
        """Obtine istoricul tichetelor pentru un asset"""
        asset = await self.getAssetById(asset_id)
        if asset:
            return asset.related_tickets
        return []
    
    async def getAllAssets(self, filters: dict = None) -> List[ConfigurationItem]:
        """Obtine toate asset-urile cu filtre optionale"""
        query = select(ConfigurationItem)
        
        if filters:
            if filters.get('status'):
                query = query.where(ConfigurationItem.status == filters['status'])
            if filters.get('category'):
                query = query.where(ConfigurationItem.category == filters['category'])
            if filters.get('owner_id'):
                query = query.where(ConfigurationItem.owner_id == filters['owner_id'])
        
        query = query.order_by(ConfigurationItem.created_date.desc())
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def updateAsset(self, asset_id: str, data: dict) -> ConfigurationItem:
        """Actualizeaza un asset"""
        asset = await self.getAssetById(asset_id)
        if not asset:
            raise ValueError("Asset negasit")
        
        for key, value in data.items():
            if hasattr(asset, key) and key not in ['id', 'created_date']:
                setattr(asset, key, value)
        
        asset.updated_date = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(asset)
        return asset
    
    async def deleteAsset(self, asset_id: str) -> None:
        """Sterge un asset"""
        asset = await self.getAssetById(asset_id)
        if asset:
            await self.db.delete(asset)
            await self.db.commit()
    
    # Helper methods
    async def _getTicketById(self, ticket_id: str) -> Optional[Ticket]:
        """Obtine tichet dupa ID"""
        result = await self.db.execute(
            select(Ticket).where(Ticket.id == ticket_id)
        )
        return result.scalar_one_or_none()
