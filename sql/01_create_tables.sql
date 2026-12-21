/*
  J1 League (2020-2025) - SQL Server tables for champions profiling.
  Note: Schema drafted with AI assistance and manually verified.
  Non-commercial portfolio project using FotMob reference data.
*/
USE J1_Champions_2020_2025;
GO

IF OBJECT_ID(N'dbo.j1_champions_metrics', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.j1_champions_metrics (
        Season           VARCHAR(10)   NOT NULL,
        Champion         NVARCHAR(120) NOT NULL,
        Category         VARCHAR(40)   NOT NULL,
        Metric           NVARCHAR(120) NOT NULL,
        Direction        VARCHAR(20)   NOT NULL,
        Champion_value   FLOAT         NOT NULL,
        League_mean      FLOAT         NOT NULL,
        Diff_vs_mean     FLOAT         NOT NULL,
        Percentile       FLOAT         NOT NULL,
        Z_score          FLOAT         NOT NULL,
        Aligned_z_score  FLOAT         NOT NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.j1_champions_categories', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.j1_champions_categories (
        Season                     VARCHAR(10)   NOT NULL,
        Champion                   NVARCHAR(120) NOT NULL,
        Category                   VARCHAR(40)   NOT NULL,
        Directional_metrics_count  INT           NOT NULL,
        Category_aligned_z         FLOAT         NOT NULL,
        Avg_percentile             FLOAT         NOT NULL,
        Avg_raw_z                  FLOAT         NOT NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.j1_league_team_metrics', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.j1_league_team_metrics (
        Season      VARCHAR(10)   NOT NULL,
        Team        NVARCHAR(120) NOT NULL,
        Metric      NVARCHAR(120) NOT NULL,
        Team_value  FLOAT         NOT NULL
    );
END;
GO
