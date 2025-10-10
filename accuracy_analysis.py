#!/usr/bin/env python3
"""
Script untuk analisis akurasi dataset APD Monitoring
Membuat tabel cek akurasi berdasarkan hasil training
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import json
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Set style untuk plotting
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class AccuracyAnalyzer:
    def __init__(self, project_root="."):
        self.project_root = Path(project_root)
        self.results = {}
        self.accuracy_table = None
        
    def load_training_results(self):
        """Load hasil training dari kedua dataset"""
        print("[INFO] Memuat hasil training...")
        
        # Load APD Detection results
        apd_path = self.project_root / "runs" / "train" / "apd_detection_combined3" / "results.csv"
        if apd_path.exists():
            apd_df = pd.read_csv(apd_path)
            self.results['apd_detection'] = apd_df
            print(f"[SUCCESS] APD Detection: {len(apd_df)} epochs loaded")
        else:
            print("[ERROR] APD Detection results not found")
            
        # Load Chinstrap results  
        chinstrap_path = self.project_root / "runs" / "train" / "chinstrap_combined" / "results.csv"
        if chinstrap_path.exists():
            chinstrap_df = pd.read_csv(chinstrap_path)
            self.results['chinstrap'] = chinstrap_df
            print(f"[SUCCESS] Chinstrap: {len(chinstrap_df)} epochs loaded")
        else:
            print("[ERROR] Chinstrap results not found")
    
    def calculate_accuracy_metrics(self):
        """Hitung metrik akurasi dari hasil training"""
        print("\n[INFO] Menghitung metrik akurasi...")
        
        metrics_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Clean column names (remove extra spaces)
            df.columns = df.columns.str.strip()
            
            # Ambil hasil terbaik (epoch terakhir atau dengan mAP tertinggi)
            best_epoch_idx = df['metrics/mAP50(B)'].idxmax()
            best_results = df.iloc[best_epoch_idx]
            
            # Hitung metrik akurasi
            precision = best_results['metrics/precision(B)']
            recall = best_results['metrics/recall(B)']
            mAP50 = best_results['metrics/mAP50(B)']
            mAP50_95 = best_results['metrics/mAP50-95(B)']
            
            # Hitung F1 Score
            f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            # Hitung akurasi berdasarkan compliance rate
            compliance_rate = (1 - (df['val/box_loss'].iloc[-1] / df['val/box_loss'].iloc[0])) * 100
            
            metrics_data.append({
                'Dataset': dataset_name.replace('_', ' ').title(),
                'Epoch Terbaik': int(best_results['epoch']),
                'Precision': round(precision * 100, 2),
                'Recall': round(recall * 100, 2),
                'F1-Score': round(f1_score * 100, 2),
                'mAP@50': round(mAP50 * 100, 2),
                'mAP@50-95': round(mAP50_95 * 100, 2),
                'Compliance Rate': round(compliance_rate, 2),
                'Training Loss (Final)': round(df['train/box_loss'].iloc[-1], 4),
                'Validation Loss (Final)': round(df['val/box_loss'].iloc[-1], 4),
                'Total Epochs': len(df)
            })
        
        self.accuracy_table = pd.DataFrame(metrics_data)
        return self.accuracy_table
    
    def create_detailed_accuracy_table(self):
        """Buat tabel akurasi yang lebih detail"""
        print("\n[INFO] Membuat tabel akurasi detail...")
        
        detailed_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Clean column names
            df.columns = df.columns.str.strip()
                
            # Analisis per epoch
            for idx, row in df.iterrows():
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
                    'Training Loss': round(row['train/box_loss'], 4),
                    'Validation Loss': round(row['val/box_loss'], 4),
                    'Learning Rate': round(row['lr/pg0'], 6)
                })
        
        return pd.DataFrame(detailed_data)
    
    def generate_performance_summary(self):
        """Generate ringkasan performa"""
        print("\n[INFO] Membuat ringkasan performa...")
        
        summary_data = []
        
        for dataset_name, df in self.results.items():
            if df is None or df.empty:
                continue
                
            # Clean column names
            df.columns = df.columns.str.strip()
                
            # Statistik performa
            best_mAP50_idx = df['metrics/mAP50(B)'].idxmax()
            best_mAP50_95_idx = df['metrics/mAP50-95(B)'].idxmax()
            best_precision_idx = df['metrics/precision(B)'].idxmax()
            best_recall_idx = df['metrics/recall(B)'].idxmax()
            
            summary_data.append({
                'Dataset': dataset_name.replace('_', ' ').title(),
                'Best mAP@50': f"{df.iloc[best_mAP50_idx]['metrics/mAP50(B)']*100:.2f}% (Epoch {int(df.iloc[best_mAP50_idx]['epoch'])})",
                'Best mAP@50-95': f"{df.iloc[best_mAP50_95_idx]['metrics/mAP50-95(B)']*100:.2f}% (Epoch {int(df.iloc[best_mAP50_95_idx]['epoch'])})",
                'Best Precision': f"{df.iloc[best_precision_idx]['metrics/precision(B)']*100:.2f}% (Epoch {int(df.iloc[best_precision_idx]['epoch'])})",
                'Best Recall': f"{df.iloc[best_recall_idx]['metrics/recall(B)']*100:.2f}% (Epoch {int(df.iloc[best_recall_idx]['epoch'])})",
                'Final mAP@50': f"{df['metrics/mAP50(B)'].iloc[-1]*100:.2f}%",
                'Final mAP@50-95': f"{df['metrics/mAP50-95(B)'].iloc[-1]*100:.2f}%",
                'Training Progress': f"{((df['train/box_loss'].iloc[0] - df['train/box_loss'].iloc[-1]) / df['train/box_loss'].iloc[0] * 100):.1f}% loss reduction"
            })
        
        return pd.DataFrame(summary_data)
    
    def create_visualizations(self):
        """Buat visualisasi performa"""
        print("\n[INFO] Membuat visualisasi...")
        
        try:
            # Setup figure
            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            fig.suptitle('Analisis Akurasi Dataset APD Monitoring', fontsize=16, fontweight='bold')
            
            colors = ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D']
            
            # 1. mAP@50 Comparison
            ax1 = axes[0, 0]
            for i, (dataset_name, df) in enumerate(self.results.items()):
                if df is not None and not df.empty:
                    # Clean column names
                    df.columns = df.columns.str.strip()
                    ax1.plot(df['epoch'], df['metrics/mAP50(B)'] * 100, 
                            label=dataset_name.replace('_', ' ').title(), 
                            color=colors[i % len(colors)], linewidth=2)
            ax1.set_title('mAP@50 Progress', fontweight='bold')
            ax1.set_xlabel('Epoch')
            ax1.set_ylabel('mAP@50 (%)')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # 2. Precision vs Recall
            ax2 = axes[0, 1]
            for i, (dataset_name, df) in enumerate(self.results.items()):
                if df is not None and not df.empty:
                    df.columns = df.columns.str.strip()
                    ax2.scatter(df['metrics/recall(B)'] * 100, df['metrics/precision(B)'] * 100,
                               label=dataset_name.replace('_', ' ').title(), 
                               color=colors[i % len(colors)], alpha=0.7, s=50)
            ax2.set_title('Precision vs Recall', fontweight='bold')
            ax2.set_xlabel('Recall (%)')
            ax2.set_ylabel('Precision (%)')
            ax2.legend()
            ax2.grid(True, alpha=0.3)
            
            # 3. Loss Comparison
            ax3 = axes[1, 0]
            for i, (dataset_name, df) in enumerate(self.results.items()):
                if df is not None and not df.empty:
                    df.columns = df.columns.str.strip()
                    ax3.plot(df['epoch'], df['val/box_loss'], 
                            label=f"{dataset_name.replace('_', ' ').title()} (Val)",
                            color=colors[i % len(colors)], linewidth=2, linestyle='-')
                    ax3.plot(df['epoch'], df['train/box_loss'], 
                            label=f"{dataset_name.replace('_', ' ').title()} (Train)",
                            color=colors[i % len(colors)], linewidth=2, linestyle='--', alpha=0.7)
            ax3.set_title('Training & Validation Loss', fontweight='bold')
            ax3.set_xlabel('Epoch')
            ax3.set_ylabel('Loss')
            ax3.legend()
            ax3.grid(True, alpha=0.3)
            
            # 4. Performance Summary
            ax4 = axes[1, 1]
            if self.accuracy_table is not None and not self.accuracy_table.empty:
                metrics = ['Precision', 'Recall', 'F1-Score', 'mAP@50', 'mAP@50-95']
                x = np.arange(len(metrics))
                width = 0.35
                
                for i, (_, row) in enumerate(self.accuracy_table.iterrows()):
                    values = [row['Precision'], row['Recall'], row['F1-Score'], 
                              row['mAP@50'], row['mAP@50-95']]
                    ax4.bar(x + i*width, values, width, 
                           label=row['Dataset'], color=colors[i % len(colors)])
                
                ax4.set_title('Performance Metrics Comparison', fontweight='bold')
                ax4.set_ylabel('Score (%)')
                ax4.set_xticks(x + width/2)
                ax4.set_xticklabels(metrics, rotation=45)
                ax4.legend()
                ax4.set_ylim(0, 100)
            
            plt.tight_layout()
            plt.savefig('accuracy_analysis_visualization.png', dpi=300, bbox_inches='tight')
            print("[SUCCESS] Visualisasi disimpan: accuracy_analysis_visualization.png")
            plt.show()
            
        except Exception as e:
            print(f"[WARNING] Error dalam membuat visualisasi: {e}")
            print("[INFO] Melanjutkan tanpa visualisasi...")
    
    def save_results(self):
        """Simpan hasil analisis"""
        print("\n[INFO] Menyimpan hasil analisis...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save accuracy table
        if self.accuracy_table is not None:
            self.accuracy_table.to_csv(f'accuracy_table_{timestamp}.csv', index=False)
            print(f"[SUCCESS] Tabel akurasi disimpan: accuracy_table_{timestamp}.csv")
        
        # Save detailed results
        detailed_table = self.create_detailed_accuracy_table()
        detailed_table.to_csv(f'detailed_accuracy_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Tabel detail disimpan: detailed_accuracy_{timestamp}.csv")
        
        # Save performance summary
        summary_table = self.generate_performance_summary()
        summary_table.to_csv(f'performance_summary_{timestamp}.csv', index=False)
        print(f"[SUCCESS] Ringkasan performa disimpan: performance_summary_{timestamp}.csv")
        
        # Save as HTML report
        self.create_html_report(timestamp)
    
    def create_html_report(self, timestamp):
        """Buat laporan HTML"""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Laporan Akurasi APD Monitoring</title>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2E86AB; }}
                h2 {{ color: #A23B72; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                th {{ background-color: #f2f2f2; font-weight: bold; }}
                .metric {{ background-color: #e8f4f8; }}
                .good {{ color: #28a745; font-weight: bold; }}
                .warning {{ color: #ffc107; font-weight: bold; }}
                .danger {{ color: #dc3545; font-weight: bold; }}
            </style>
        </head>
        <body>
            <h1>📊 Laporan Akurasi Dataset APD Monitoring</h1>
            <p><strong>Tanggal Analisis:</strong> {datetime.now().strftime("%d %B %Y, %H:%M:%S")}</p>
            
            <h2>🎯 Tabel Akurasi Utama</h2>
            {self.accuracy_table.to_html(index=False, classes='metric') if self.accuracy_table is not None else '<p>Tidak ada data tersedia</p>'}
            
            <h2>📈 Ringkasan Performa</h2>
            {self.generate_performance_summary().to_html(index=False, classes='metric') if not self.generate_performance_summary().empty else '<p>Tidak ada data tersedia</p>'}
            
            <h2>📋 Detail Per Epoch</h2>
            {self.create_detailed_accuracy_table().to_html(index=False, classes='metric') if not self.create_detailed_accuracy_table().empty else '<p>Tidak ada data tersedia</p>'}
            
            <h2>🔍 Interpretasi Hasil</h2>
            <ul>
                <li><strong>Precision:</strong> Persentase deteksi yang benar dari total prediksi</li>
                <li><strong>Recall:</strong> Persentase objek yang berhasil dideteksi dari total objek sebenarnya</li>
                <li><strong>F1-Score:</strong> Rata-rata harmonik antara Precision dan Recall</li>
                <li><strong>mAP@50:</strong> Mean Average Precision dengan IoU threshold 0.5</li>
                <li><strong>mAP@50-95:</strong> Mean Average Precision dengan IoU threshold 0.5-0.95</li>
            </ul>
            
            <h2>💡 Rekomendasi</h2>
            <ul>
                <li>Model dengan mAP@50 > 80% dianggap sangat baik</li>
                <li>Model dengan F1-Score > 85% menunjukkan keseimbangan yang baik</li>
                <li>Gap antara training dan validation loss yang kecil menunjukkan model yang tidak overfitting</li>
                <li>Peningkatan mAP@50-95 menunjukkan kemampuan deteksi yang lebih robust</li>
            </ul>
        </body>
        </html>
        """
        
        with open(f'accuracy_report_{timestamp}.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
        print(f"[SUCCESS] Laporan HTML disimpan: accuracy_report_{timestamp}.html")
    
    def run_analysis(self):
        """Jalankan analisis lengkap"""
        print("[START] Memulai analisis akurasi dataset...")
        print("=" * 60)
        
        # Load data
        self.load_training_results()
        
        if not self.results:
            print("[ERROR] Tidak ada data training yang ditemukan!")
            return
        
        # Calculate metrics
        self.calculate_accuracy_metrics()
        
        # Display results
        print("\n" + "="*60)
        print("TABEL AKURASI UTAMA")
        print("="*60)
        if self.accuracy_table is not None:
            print(self.accuracy_table.to_string(index=False))
        
        print("\n" + "="*60)
        print("RINGKASAN PERFORMA")
        print("="*60)
        summary = self.generate_performance_summary()
        print(summary.to_string(index=False))
        
        # Create visualizations
        self.create_visualizations()
        
        # Save results
        self.save_results()
        
        print("\n" + "="*60)
        print("[SUCCESS] Analisis selesai! File hasil telah disimpan.")
        print("="*60)

def main():
    """Main function"""
    analyzer = AccuracyAnalyzer()
    analyzer.run_analysis()

if __name__ == "__main__":
    main()
