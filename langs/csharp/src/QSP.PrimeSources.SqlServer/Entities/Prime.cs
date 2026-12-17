namespace QSP.PrimeSources.SqlServer.Entities;

public partial class Prime
{
    public int PRM_Prime_PK { get; set; }

    public int PRM_Digits { get; set; }

    public string PRM_Value { get; set; } = null!;
}
