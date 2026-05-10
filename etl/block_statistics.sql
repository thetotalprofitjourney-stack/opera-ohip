-- ─────────────────────────────────────────────────────────────────────────────
-- block_statistics
-- Un único registro por (block_id, hotel_id).
-- Fuente: GET /blk/v1/hotels/{hotelId}/blocks/{blockId}
--         ?fetchInstructions=Block          (blockDetails + catering summary)
--         &fetchInstructions=SummaryStatistics  (Potential / Actual / Variance)
--         &fetchInstructions=PrimaryOwners
--         &fetchInstructions=PrimaryProfiles
--         &fetchInstructions=PrimaryRates
--
-- Nota: collectionFormat=multi → el parámetro fetchInstructions se repite,
--       NO se usa coma: ...=Block,SummaryStatistics es incorrecto en esta API.
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE block_statistics (

    -- ── Clave ─────────────────────────────────────────────────────────────────
    -- blockIdList[idContext='OPERA'].id
    block_id                        BIGINT          NOT NULL,
    hotel_id                        VARCHAR(20)     NOT NULL,

    -- ── Identidad ── fetchInstruction: Block ──────────────────────────────────
    -- blockDetails.blockCode
    block_code                      VARCHAR(20),
    -- blockDetails.blockName
    block_name                      VARCHAR(2000),
    -- blockDetails.cateringOnlyBlock
    catering_only_block             BOOLEAN,
    -- blockDetails.blockClassification
    block_classification            VARCHAR(50),
    -- masterBlockInfo.blockIdList[idContext='OPERA'].id  (null si no es sub-bloque)
    master_block_id                 BIGINT,

    -- ── Fechas ── fetchInstruction: Block ─────────────────────────────────────
    -- blockDetails.timeSpan.startDate
    start_date                      DATE,
    -- blockDetails.timeSpan.endDate
    end_date                        DATE,
    -- blockDetails.cutOffDate
    cutoff_date                     DATE,
    -- blockDetails.cancellationDetails.date
    cancellation_date               DATE,

    -- ── Estado ── fetchInstruction: Block ─────────────────────────────────────
    -- blockDetails.blockStatus.bookingStatus.code
    block_status                    VARCHAR(20),
    -- catering.cateringStatus.bookingStatus.code
    catering_status                 VARCHAR(20),

    -- ── Segmentación ── fetchInstruction: Block ───────────────────────────────
    -- blockDetails.marketCode.code
    market_code                     VARCHAR(20),
    -- blockDetails.sourceOfSale.code
    source_code                     VARCHAR(20),
    -- blockDetails.bookingType.code
    booking_type                    VARCHAR(50),
    -- blockDetails.currencyCode
    currency_code                   VARCHAR(10),

    -- ── Owners ── fetchInstruction: PrimaryOwners ─────────────────────────────
    -- blockDetails.primaryOwners.blockOwner.ownerCode
    block_owner_code                VARCHAR(20),
    -- blockDetails.primaryOwners.roomsOwner.ownerCode
    rooms_owner_code                VARCHAR(20),
    -- blockDetails.primaryOwners.cateringOwner.ownerCode
    catering_owner_code             VARCHAR(20),

    -- ── Perfiles ── fetchInstruction: PrimaryProfiles ─────────────────────────
    -- blockDetails.primaryProfiles.account.profile.companyName
    primary_account_name            VARCHAR(200),
    -- blockDetails.primaryProfiles.contact.profile.name (givenName + surname)
    primary_contact_name            VARCHAR(200),

    -- ── Rate ── fetchInstruction: PrimaryRates ────────────────────────────────
    -- blockDetails.primaryRatePlanCodes.blockRatePlanCode.code
    rate_plan_code                  VARCHAR(20),

    -- ── Flag catering ─────────────────────────────────────────────────────────
    -- True si catering.cateringStatus existe → el bloque tiene eventos OSEM.
    -- Usar para filtrar qué blockIds necesitan una llamada adicional a EVM API.
    has_catering                    BOOLEAN         NOT NULL DEFAULT FALSE,

    -- ── POTENTIAL ── fetchInstruction: SummaryStatistics ──────────────────────
    -- statistics[statisticType='Potential']
    pot_rooms_sold                  INTEGER,
    pot_avg_room_rate               NUMERIC(18,6),
    pot_room_revenue                NUMERIC(18,6),
    pot_fnb_revenue                 NUMERIC(18,6),
    pot_other_revenue               NUMERIC(18,6),
    pot_catering_revenue            NUMERIC(18,6),
    pot_catering_other_revenue      NUMERIC(18,6),
    pot_total_revenue               NUMERIC(18,6),

    -- ── ACTUAL ── fetchInstruction: SummaryStatistics ─────────────────────────
    -- statistics[statisticType='Actual']
    act_rooms_sold                  INTEGER,
    act_avg_room_rate               NUMERIC(18,6),
    act_room_revenue                NUMERIC(18,6),
    act_fnb_revenue                 NUMERIC(18,6),
    act_other_revenue               NUMERIC(18,6),
    act_catering_revenue            NUMERIC(18,6),
    act_catering_other_revenue      NUMERIC(18,6),
    act_total_revenue               NUMERIC(18,6),

    -- ── VARIANCE ── fetchInstruction: SummaryStatistics ───────────────────────
    -- statistics[statisticType='Variance']
    -- Nota: var_rooms_sold = % de pickup expresado por Opera (ej: 100 = sin remanente)
    var_rooms_sold                  INTEGER,
    var_avg_room_rate               NUMERIC(18,6),
    var_room_revenue                NUMERIC(18,6),
    var_fnb_revenue                 NUMERIC(18,6),
    var_other_revenue               NUMERIC(18,6),
    var_catering_revenue            NUMERIC(18,6),
    var_catering_other_revenue      NUMERIC(18,6),
    var_total_revenue               NUMERIC(18,6),

    -- ── Auditoría ─────────────────────────────────────────────────────────────
    last_fetched_at                 TIMESTAMPTZ     NOT NULL DEFAULT now(),
    created_at                      TIMESTAMPTZ     NOT NULL DEFAULT now(),

    PRIMARY KEY (block_id, hotel_id)
);

CREATE INDEX idx_block_statistics_hotel_dates
    ON block_statistics (hotel_id, start_date, end_date);

CREATE INDEX idx_block_statistics_status
    ON block_statistics (hotel_id, block_status);

CREATE INDEX idx_block_statistics_market
    ON block_statistics (hotel_id, market_code);

-- Índice para filtrar rápido los que necesitan llamada a EVM
CREATE INDEX idx_block_statistics_has_catering
    ON block_statistics (hotel_id, has_catering)
    WHERE has_catering = TRUE;
