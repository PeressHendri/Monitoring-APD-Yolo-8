#!/usr/bin/env python3
"""
Script untuk membuat tabel akurasi numerik dataset APD Monitoring
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

class AccuracyTableGenerator:
    def __init__(self, project_root="."):
        self.project_root = Path(project_root)
        self.results = {}
        
    def load_training_results(self):
        """Load hasil training dari kedua dataset"""
        print("[INFO] Memuat hasil training...")
        
        # Load APD Detection results
        apd_path = self.project_root / "runs" / "train" / "apd_detection_combined3" / "results.csv"
        if apd_path.exists():
            apd_df = pd.read_csv(apd_path)
            # Clean column names
            apd_df.columns = apd_df.columns.str.strip()
            self.results['apd_detection'] = apd_df
            print(f"[SUCCESS] APD Detection: {len(apd_df)} epochs loaded")
        else:
            print("[ERROR] APD Detection results not found")
            
        # Load Chinstrap results  
        chinstrap_path = self.project_root / "runs" / "train" / "chinstrap_combined" / "results.csv"
        if chinstrap_path.exists():
            chinstrap_df = pd.read_csv(chinstrap_path)
            # Clean column names
            chinstrap_df.columns = chinstrap_df.columns.str.strip()
            self.results['chinstrap'] = chinstrap_df
            print(f"[SUCCESS] Chinstrap: {len(chinstrap_df)} epochs loaded")
        else:
            print("[ERROR] Chinstrap results not found")
    
    def create_summary_table(self):
        """Buat tabel ringkasan akurasi"""
        print("\n[INFO] Membuat tabel ringkasan...")
        
        summary_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Ambil hasil terbaik
            best_mAP50_idx = df['metrics/mAP50(B)'].idxmax()
            best_results = df.iloc[best_mAP50_idx]
            
            # Hitung metrik
            precision = best_results['metrics/precision(B)'] * 100
            recall = best_results['metrics/recall(B)'] * 100
            mAP50 = best_results['metrics/mAP50(B)'] * 100
            mAP50_95 = best_results['metrics/mAP50-95(B)'] * 100
            f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            # Hitung statistik training
            final_train_loss = df['train/box_loss'].iloc[-1]
            final_val_loss = df['val/box_loss'].iloc[-1]
            loss_reduction = ((df['train/box_loss'].iloc[0] - final_train_loss) / df['train/box_loss'].iloc[0]) * 100
            
            summary_data.append({
                'Dataset': dataset_name.replace('_', ' ').title(),
                'Best Epoch': int(best_results['epoch']),
                'Precision (%)': round(precision, 2),
                'Recall (%)': round(recall, 2),
                'F1-Score (%)': round(f1_score, 2),
                'mAP@50 (%)': round(mAP50, 2),
                'mAP@50-95 (%)': round(mAP50_95, 2),
                'Final Train Loss': round(final_train_loss, 4),
                'Final Val Loss': round(final_val_loss, 4),
                'Loss Reduction (%)': round(loss_reduction, 1),
                'Total Epochs': len(df)
            })
        
        return pd.DataFrame(summary_data)
    
    def create_detailed_table(self):
        """Buat tabel detail per epoch"""
        print("\n[INFO] Membuat tabel detail...")
        
        detailed_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Ambil 10 epoch terakhir untuk analisis
            recent_epochs = df.tail(10)
            
            for _, row in recent_epochs.iterrows():
                precision = row['metrics/precision(B)'] * 100
                recall = row['metrics/recall(B)'] * 100
                mAP50 = row['metrics/mAP50(B)'] * 100
                mAP50_95 = row['metrics/mAP50-95(B)'] * 100
                f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
                
                detailed_data.append({
                    'Dataset': dataset_name.replace('_', ' ').title(),
                    'Epoch': int(row['epoch']),
                    'Precision (%)': round(precision, 2),
                    'Recall (%)': round(recall, 2),
                    'F1-Score (%)': round(f1_score, 2),
                    'mAP@50 (%)': round(mAP50, 2),
                    'mAP@50-95 (%)': round(mAP50_95, 2),
                    'Train Loss': round(row['train/box_loss'], 4),
                    'Val Loss': round(row['val/box_loss'], 4),
                    'Learning Rate': round(row['lr/pg0'], 6)
                })
        
        return pd.DataFrame(detailed_data)
    
    def create_comparison_table(self):
        """Buat tabel perbandingan performa"""
        print("\n[INFO] Membuat tabel perbandingan...")
        
        comparison_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Statistik performa
            best_mAP50_idx = df['metrics/mAP50(B)'].idxmax()
            best_mAP50_95_idx = df['metrics/mAP50-95(B)'].idxmax()
            best_precision_idx = df['metrics/precision(B)'].idxmax()
            best_recall_idx = df['metrics/recall(B)'].idxmax()
            
            # Final values
            final_precision = df['metrics/precision(B)'].iloc[-1] * 100
            final_recall = df['metrics/recall(B)'].iloc[-1] * 100
            final_mAP50 = df['metrics/mAP50(B)'].iloc[-1] * 100
            final_mAP50_95 = df['metrics/mAP50-95(B)'].iloc[-1] * 100
            final_f1 = 2 * (final_precision * final_recall) / (final_precision + final_recall) if (final_precision + final_recall) > 0 else 0
            
            comparison_data.append({
                'Dataset': dataset_name.replace('_', ' ').title(),
                'Best mAP@50': f"{df.iloc[best_mAP50_idx]['metrics/mAP50(B)']*100:.2f}% (E{int(df.iloc[best_mAP50_idx]['epoch'])})",
                'Best mAP@50-95': f"{df.iloc[best_mAP50_95_idx]['metrics/mAP50-95(B)']*100:.2f}% (E{int(df.iloc[best_mAP50_95_idx]['epoch'])})",
                'Best Precision': f"{df.iloc[best_precision_idx]['metrics/precision(B)']*100:.2f}% (E{int(df.iloc[best_precision_idx]['epoch'])})",
                'Best Recall': f"{df.iloc[best_recall_idx]['metrics/recall(B)']*100:.2f}% (E{int(df.iloc[best_recall_idx]['epoch'])})",
                'Final mAP@50': f"{final_mAP50:.2f}%",
                'Final mAP@50-95': f"{final_mAP50_95:.2f}%",
                'Final F1-Score': f"{final_f1:.2f}%",
                'Training Progress': f"{((df['train/box_loss'].iloc[0] - df['train/box_loss'].iloc[-1]) / df['train/box_loss'].iloc[0] * 100):.1f}%"
            })
        
        return pd.DataFrame(comparison_data)
    
    def create_performance_ranking(self):
        """Buat ranking performa"""
        print("\n[INFO] Membuat ranking performa...")
        
        ranking_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Ambil nilai final
            final_precision = df['metrics/precision(B)'].iloc[-1] * 100
            final_recall = df['metrics/recall(B)'].iloc[-1] * 100
            final_mAP50 = df['metrics/mAP50(B)'].iloc[-1] * 100
            final_mAP50_95 = df['metrics/mAP50-95(B)'].iloc[-1] * 100
            final_f1 = 2 * (final_precision * final_recall) / (final_precision + final_recall) if (final_precision + final_recall) > 0 else 0
            
            # Hitung overall score (rata-rata dari semua metrik)
            overall_score = (final_precision + final_recall + final_mAP50 + final_mAP50_95 + final_f1) / 5
            
            ranking_data.append({
                'Dataset': dataset_name.replace('_', ' ').title(),
                'Overall Score': round(overall_score, 2),
                'Precision': round(final_precision, 2),
                'Recall': round(final_recall, 2),
                'F1-Score': round(final_f1, 2),
                'mAP@50': round(final_mAP50, 2),
                'mAP@50-95': round(final_mAP50_95, 2),
                'Rank': 0  # Will be filled after sorting
            })
        
        # Sort by overall score and assign ranks
        ranking_df = pd.DataFrame(ranking_data)
        ranking_df = ranking_df.sort_values('Overall Score', ascending=False).reset_index(drop=True)
        ranking_df['Rank'] = range(1, len(ranking_df) + 1)
        
        return ranking_df
    
    def save_tables(self):
        """Simpan semua tabel"""
        print("\n[INFO] Menyimpan tabel...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Summary table
        summary_table = self.create_summary_table()
        summary_table.to_csv(f'accuracy_summary_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Tabel ringkasan: accuracy_summary_{timestamp}.csv")
        
        # Detailed table
        detailed_table = self.create_detailed_table()
        detailed_table.to_csv(f'accuracy_detailed_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Tabel detail: accuracy_detailed_{timestamp}.csv")
        
        # Comparison table
        comparison_table = self.create_comparison_table()
        comparison_table.to_csv(f'accuracy_comparison_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Tabel perbandingan: accuracy_comparison_{timestamp}.csv")
        
        # Ranking table
        ranking_table = self.create_performance_ranking()
        ranking_table.to_csv(f'accuracy_ranking_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Tabel ranking: accuracy_ranking_{timestamp}.csv")
        
        return {
            'summary': summary_table,
            'detailed': detailed_table,
            'comparison': comparison_table,
            'ranking': ranking_table
        }
    
    def display_tables(self):
        """Tampilkan tabel di console"""
        print("\n" + "="*80)
        print("TABEL RINGKASAN AKURASI")
        print("="*80)
        summary_table = self.create_summary_table()
        print(summary_table.to_string(index=False))
        
        print("\n" + "="*80)
        print("TABEL PERBANDINGAN PERFORMA")
        print("="*80)
        comparison_table = self.create_comparison_table()
        print(comparison_table.to_string(index=False))
        
        print("\n" + "="*80)
        print("RANKING PERFORMA")
        print("="*80)
        ranking_table = self.create_performance_ranking()
        print(ranking_table.to_string(index=False))
        
        print("\n" + "="*80)
        print("TABEL DETAIL (10 EPOCH TERAKHIR)")
        print("="*80)
        detailed_table = self.create_detailed_table()
        print(detailed_table.to_string(index=False))
    
    def run_analysis(self):
        """Jalankan analisis lengkap"""
        print("[START] Membuat tabel akurasi numerik...")
        print("="*60)
        
        # Load data
        self.load_training_results()
        
        if not self.results:
            print("[ERROR] Tidak ada data training yang ditemukan!")
            return
        
        # Display tables
        self.display_tables()
        
        # Save tables
        tables = self.save_tables()
        
        print("\n" + "="*60)
        print("[SUCCESS] Analisis selesai! File tabel telah disimpan.")
        print("="*60)
        
        return tables

def main():
    """Main function"""
    generator = AccuracyTableGenerator()
    generator.run_analysis()

if __name__ == "__main__":
    main()
