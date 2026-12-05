"""Endpoints bibliothèque produits, produits gagnants, favoris."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Ad, Favorite, Product, Profile
from app.schemas import (
    AdOut,
    FavoriteOut,
    ProductDetailOut,
    ProductLibraryItem,
    ProductOut,
)

router = APIRouter(tags=["produits"])


@router.get("/products", response_model=list[ProductLibraryItem])
async def list_products(
    category: str | None = None,
    page: int = 1,
    page_size: int = Query(20, le=50),
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Bibliothèque produits curée, triée par momentum (trend_score)."""
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    stmt = stmt.order_by(Product.trend_score.desc().nullslast())
    rows = (await session.execute(stmt.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    return [
        ProductLibraryItem(
            id=p.id,
            name=p.name,
            slug=p.slug,
            category=p.category,
            description=p.description,
            suggested_price=float(p.suggested_price) if p.suggested_price is not None else None,
            cost_price=float(p.cost_price) if p.cost_price is not None else None,
            images=p.images or [],
            trend_score=p.trend_score,
            angles_count=len(p.marketing_angles or []),
            scripts_count=len(p.ad_scripts or []),
            related_count=len(p.related_ad_ids or []),
        )
        for p in rows
    ]


@router.get("/products/winning", response_model=list[AdOut])
async def winning_products(
    africa_only: bool = True,
    min_score: int = 70,
    limit: int = Query(20, le=50),
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Top des publicités au meilleur score gagnant (filtrable Afrique)."""
    from app.services.scoring import AFRICA_COUNTRIES

    stmt = select(Ad).where(Ad.winning_score >= min_score)
    if africa_only:
        stmt = stmt.where(Ad.countries.overlap(list(AFRICA_COUNTRIES)))
    stmt = stmt.order_by(Ad.winning_score.desc().nullslast()).limit(limit)
    return (await session.execute(stmt)).scalars().all()


@router.get("/products/{product_id}", response_model=ProductDetailOut)
async def product_detail(
    product_id: UUID,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Fiche produit : contenu marketing pré-généré + publicités similaires."""
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Produit introuvable")

    related_ads = []
    if product.related_ad_ids:
        ads = (
            await session.execute(select(Ad).where(Ad.id.in_(product.related_ad_ids)))
        ).scalars().all()
        # Conserver l'ordre défini dans related_ad_ids, trier par score décroissant
        ads = sorted(ads, key=lambda a: a.winning_score or 0, reverse=True)
        related_ads = [AdOut.model_validate(a) for a in ads]

    return ProductDetailOut(
        id=product.id,
        name=product.name,
        slug=product.slug,
        category=product.category,
        description=product.description,
        cost_price=float(product.cost_price) if product.cost_price is not None else None,
        suggested_price=float(product.suggested_price) if product.suggested_price is not None else None,
        images=product.images or [],
        videos=product.videos or [],
        marketing_angles=product.marketing_angles or [],
        ad_scripts=product.ad_scripts or [],
        related_ads=related_ads,
        trend_score=product.trend_score,
    )


@router.post("/favorites")
async def add_favorite(
    ad_id: str | None = None,
    product_id: str | None = None,
    note: str | None = None,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if bool(ad_id) == bool(product_id):
        raise HTTPException(422, "Fournir exactement ad_id OU product_id.")
    fav = Favorite(user_id=user.id, ad_id=ad_id, product_id=product_id, note=note)
    session.add(fav)
    await session.flush()
    return {"id": str(fav.id), "ok": True}


@router.get("/favorites", response_model=list[FavoriteOut])
async def list_favorites(
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Liste les favoris de l'utilisateur, avec la pub ou le produit associé."""
    favs = (
        await session.execute(
            select(Favorite)
            .where(Favorite.user_id == user.id)
            .order_by(Favorite.created_at.desc())
        )
    ).scalars().all()

    # Hydratation groupée (évite le N+1) : on charge en une fois les pubs/produits référencés.
    ad_ids = [f.ad_id for f in favs if f.ad_id]
    product_ids = [f.product_id for f in favs if f.product_id]

    ads_map: dict = {}
    if ad_ids:
        ads = (await session.execute(select(Ad).where(Ad.id.in_(ad_ids)))).scalars().all()
        ads_map = {a.id: a for a in ads}

    products_map: dict = {}
    if product_ids:
        prods = (await session.execute(select(Product).where(Product.id.in_(product_ids)))).scalars().all()
        products_map = {p.id: p for p in prods}

    return [
        FavoriteOut(
            id=f.id,
            note=f.note,
            created_at=f.created_at,
            ad=AdOut.model_validate(ads_map[f.ad_id]) if f.ad_id in ads_map else None,
            product=ProductOut.model_validate(products_map[f.product_id])
            if f.product_id in products_map else None,
        )
        for f in favs
    ]


@router.delete("/favorites/{fav_id}")
async def remove_favorite(
    fav_id: str,
    user: Profile = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Retire un favori (seulement s'il appartient à l'utilisateur)."""
    fav = await session.get(Favorite, fav_id)
    if fav is None or fav.user_id != user.id:
        raise HTTPException(404, "Favori introuvable")
    await session.delete(fav)
    await session.flush()
    return {"ok": True}
