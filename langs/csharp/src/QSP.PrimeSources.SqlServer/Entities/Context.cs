using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore;

namespace QSP.PrimeSources.SqlServer.Entities;

public partial class Context : DbContext
{
    public Context(DbContextOptions<Context> options)
        : base(options)
    {
    }

    public virtual DbSet<Prime> Prime { get; set; }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Prime>(entity =>
        {
            entity.HasKey(e => e.PRM_Prime_PK);

            entity.Property(e => e.PRM_Value)
                .HasMaxLength(50)
                .IsUnicode(false);
        });

        OnModelCreatingPartial(modelBuilder);
    }

    partial void OnModelCreatingPartial(ModelBuilder modelBuilder);
}
